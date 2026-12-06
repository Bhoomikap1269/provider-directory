import pytest

from tests.conftest import make_npi, provider_payload


@pytest.fixture
def create(client, write_headers):
    def _create(seed=1, **overrides):
        res = client.post("/v1/providers", headers=write_headers, json=provider_payload(seed, **overrides))
        assert res.status_code == 201, res.json()
        return res.json()

    return _create


class TestCreate:
    def test_creates_and_normalizes(self, client, write_headers):
        body = provider_payload(1, phone="(317) 555-0142")
        body["locations"][0]["state"] = "in"
        res = client.post("/v1/providers", headers=write_headers, json=body)

        assert res.status_code == 201
        assert res.headers["location"] == f"/v1/providers/{body['npi']}"
        data = res.json()
        assert data["phone"] == "+13175550142"
        assert data["locations"][0]["state"] == "IN"
        assert data["accepting_new_patients"] is True  # default added in 1.1.0
        assert "id" not in data  # NPI is the public identifier; the DB id stays internal

    def test_duplicate_npi_is_409(self, client, write_headers, create):
        create(1)
        res = client.post("/v1/providers", headers=write_headers, json=provider_payload(1))
        assert res.status_code == 409
        assert res.json()["error"]["code"] == "duplicate_npi"

    def test_validation_errors_name_each_field(self, client, write_headers):
        body = provider_payload(1, npi="1234567890", email="not-an-email", nickname="Doc")
        body["locations"][0]["state"] = "ZZ"
        res = client.post("/v1/providers", headers=write_headers, json=body)

        assert res.status_code == 422
        error = res.json()["error"]
        assert error["code"] == "validation_error"
        fields = {d["field"] for d in error["details"]}
        assert fields == {"npi", "email", "nickname", "locations.0.state"}

    def test_only_one_primary_location(self, client, write_headers):
        loc = {"address_line1": "1 A St", "city": "Carmel", "state": "IN", "zip": "46032", "is_primary": True}
        res = client.post("/v1/providers", headers=write_headers, json=provider_payload(1, locations=[loc, loc]))
        assert res.status_code == 422
        assert "at most one location can be primary" in res.text

    def test_malformed_json_is_422(self, client, write_headers):
        res = client.post(
            "/v1/providers",
            headers={**write_headers, "Content-Type": "application/json"},
            content=b"{not json",
        )
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "validation_error"


class TestRead:
    def test_get_by_npi(self, client, read_headers, create):
        created = create(1)
        res = client.get(f"/v1/providers/{created['npi']}", headers=read_headers)
        assert res.status_code == 200
        assert res.json() == created

    def test_unknown_npi_is_404(self, client, read_headers):
        res = client.get(f"/v1/providers/{make_npi(999)}", headers=read_headers)
        assert res.status_code == 404
        assert res.json()["error"]["code"] == "provider_not_found"

    def test_unknown_route_uses_error_shape(self, client):
        res = client.get("/v2/providers")
        assert res.status_code == 404
        assert res.json()["error"]["code"] == "not_found"


class TestSearch:
    @pytest.fixture(autouse=True)
    def data(self, create):
        def loc(state, zip_code):
            return [{"address_line1": "1 A St", "city": "X", "state": state, "zip": zip_code}]

        create(1, last_name="Adams", specialty="Cardiology", locations=loc("IN", "46204-1234"))
        create(2, last_name="Baker", specialty="cardiology", locations=loc("OH", "43215"))
        create(3, last_name="Baxter", specialty="Pediatrics", locations=loc("IN", "46032"))
        create(4, last_name="O_Neil", specialty="Pediatrics", accepting_new_patients=False, locations=[])

    def search(self, client, headers, **params):
        res = client.get("/v1/providers", headers=headers, params=params)
        assert res.status_code == 200, res.json()
        return res.json()

    def names(self, page):
        return [p["last_name"] for p in page["items"]]

    def test_no_filters_returns_all_sorted(self, client, read_headers):
        page = self.search(client, read_headers)
        assert page["total"] == 4
        assert self.names(page) == ["Adams", "Baker", "Baxter", "O_Neil"]

    def test_specialty_is_case_insensitive(self, client, read_headers):
        assert self.names(self.search(client, read_headers, specialty="CARDIOLOGY")) == ["Adams", "Baker"]

    def test_name_prefix(self, client, read_headers):
        assert self.names(self.search(client, read_headers, name="ba")) == ["Baker", "Baxter"]

    def test_name_wildcards_are_literal(self, client, read_headers):
        # "_" is a LIKE wildcard. Escaped, "o_" must only match the literal underscore.
        assert self.names(self.search(client, read_headers, name="o_")) == ["O_Neil"]
        assert self.search(client, read_headers, name="%a")["total"] == 0

    def test_state(self, client, read_headers):
        assert self.names(self.search(client, read_headers, state="in")) == ["Adams", "Baxter"]

    def test_zip_matches_first_five_digits(self, client, read_headers):
        assert self.names(self.search(client, read_headers, zip="46204")) == ["Adams"]
        assert self.names(self.search(client, read_headers, zip="46204-9999")) == ["Adams"]

    def test_accepting_new_patients(self, client, read_headers):
        page = self.search(client, read_headers, accepting_new_patients="false")
        assert self.names(page) == ["O_Neil"]

    def test_filters_combine(self, client, read_headers):
        page = self.search(client, read_headers, specialty="pediatrics", state="IN")
        assert self.names(page) == ["Baxter"]

    def test_pagination(self, client, read_headers):
        page = self.search(client, read_headers, page=2, page_size=3)
        assert page["total"] == 4
        assert page["page"] == 2
        assert self.names(page) == ["O_Neil"]

    @pytest.mark.parametrize(
        "params", [{"state": "XX"}, {"zip": "123"}, {"page_size": 101}, {"page": 0}, {"name": "a"}]
    )
    def test_bad_query_params_are_422(self, client, read_headers, params):
        res = client.get("/v1/providers", headers=read_headers, params=params)
        assert res.status_code == 422
        assert res.json()["error"]["details"][0]["field"] == next(iter(params))


class TestUpdate:
    def test_partial_update_leaves_other_fields(self, client, write_headers, create):
        created = create(1)
        res = client.patch(
            f"/v1/providers/{created['npi']}",
            headers=write_headers,
            json={"specialty": "Internal Medicine", "accepting_new_patients": False},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["specialty"] == "Internal Medicine"
        assert data["accepting_new_patients"] is False
        assert data["last_name"] == created["last_name"]
        assert data["locations"] == created["locations"]

    def test_locations_are_replaced(self, client, write_headers, create):
        created = create(1)
        new = [{"address_line1": "9 B Ave", "city": "Fishers", "state": "IN", "zip": "46037"}]
        res = client.patch(f"/v1/providers/{created['npi']}", headers=write_headers, json={"locations": new})
        assert [loc["city"] for loc in res.json()["locations"]] == ["Fishers"]

    def test_npi_cannot_change(self, client, write_headers, create):
        created = create(1)
        res = client.patch(f"/v1/providers/{created['npi']}", headers=write_headers, json={"npi": make_npi(2)})
        assert res.status_code == 422

    def test_unknown_npi_is_404(self, client, write_headers):
        res = client.patch(f"/v1/providers/{make_npi(9)}", headers=write_headers, json={"specialty": "X"})
        assert res.status_code == 404

    def test_two_primaries_rejected(self, client, write_headers, create):
        created = create(1)
        loc = {"address_line1": "1 A St", "city": "Carmel", "state": "IN", "zip": "46032", "is_primary": True}
        res = client.patch(f"/v1/providers/{created['npi']}", headers=write_headers, json={"locations": [loc, loc]})
        assert res.status_code == 422


class TestDelete:
    def test_delete_removes_provider_and_locations(self, client, write_headers, read_headers, create):
        created = create(1)
        assert client.delete(f"/v1/providers/{created['npi']}", headers=write_headers).status_code == 204
        assert client.get(f"/v1/providers/{created['npi']}", headers=read_headers).status_code == 404
        assert client.get("/v1/providers", headers=read_headers, params={"state": "IN"}).json()["total"] == 0

    def test_unknown_npi_is_404(self, client, write_headers):
        assert client.delete(f"/v1/providers/{make_npi(9)}", headers=write_headers).status_code == 404


class TestSpecialties:
    def test_counts_merge_case_and_sort_by_count(self, client, read_headers, create):
        create(1, specialty="Cardiology")
        create(2, specialty="cardiology")
        create(3, specialty="Pediatrics")
        res = client.get("/v1/specialties", headers=read_headers)
        assert res.status_code == 200
        assert res.json()["items"] == [
            {"specialty": "Cardiology", "providers": 2},
            {"specialty": "Pediatrics", "providers": 1},
        ]

    def test_ties_sort_alphabetically(self, client, read_headers, create):
        create(1, specialty="Urology")
        create(2, specialty="Allergy")
        names = [i["specialty"] for i in client.get("/v1/specialties", headers=read_headers).json()["items"]]
        assert names == ["Allergy", "Urology"]

    def test_state_filter(self, client, read_headers, create):
        oh = [{"address_line1": "1 A St", "city": "Columbus", "state": "OH", "zip": "43215"}]
        create(1, specialty="Cardiology")  # default location is in IN
        create(2, specialty="Pediatrics", locations=oh)
        res = client.get("/v1/specialties", headers=read_headers, params={"state": "oh"})
        assert res.json()["items"] == [{"specialty": "Pediatrics", "providers": 1}]

    def test_empty_directory(self, client, read_headers):
        assert client.get("/v1/specialties", headers=read_headers).json() == {"items": []}

    def test_needs_a_key(self, client):
        assert client.get("/v1/specialties").status_code == 401

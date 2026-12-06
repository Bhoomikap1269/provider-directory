import pytest

from app.validators import is_valid_npi, normalize_phone, normalize_state, normalize_zip, npi_check_digit


class TestNpi:
    def test_known_valid_npi(self):
        # 1234567893 is the example NPI from the CMS check-digit documentation.
        assert npi_check_digit("123456789") == 3
        assert is_valid_npi("1234567893")

    @pytest.mark.parametrize(
        "value",
        [
            "1234567890",  # wrong check digit
            "3234567893",  # must start with 1 or 2
            "123456789",  # too short
            "12345678933",  # too long
            "12345678a3",  # not all digits
            "",
        ],
    )
    def test_invalid(self, value):
        assert not is_valid_npi(value)

    def test_every_check_digit_is_reachable(self):
        digits = {npi_check_digit(f"1{n:08d}") for n in range(50)}
        assert digits == set(range(10))


class TestState:
    def test_normalizes_case_and_space(self):
        assert normalize_state(" in ") == "IN"
        assert normalize_state("pr") == "PR"  # territories count

    @pytest.mark.parametrize("value", ["XX", "Indiana", "I", ""])
    def test_rejects_unknown(self, value):
        with pytest.raises(ValueError):
            normalize_state(value)


class TestZip:
    @pytest.mark.parametrize("value", ["46204", "46204-1234", " 46204 "])
    def test_accepts(self, value):
        assert normalize_zip(value) == value.strip()

    @pytest.mark.parametrize("value", ["4620", "462041", "46204-12", "ABCDE"])
    def test_rejects(self, value):
        with pytest.raises(ValueError):
            normalize_zip(value)


class TestPhone:
    @pytest.mark.parametrize(
        "value", ["(317) 555-0142", "317.555.0142", "3175550142", "+1 317 555 0142", "1-317-555-0142"]
    )
    def test_normalizes_to_e164(self, value):
        assert normalize_phone(value) == "+13175550142"

    @pytest.mark.parametrize("value", ["555-0142", "017-555-0142", "+44 20 7946 0958", "phone"])
    def test_rejects(self, value):
        with pytest.raises(ValueError):
            normalize_phone(value)

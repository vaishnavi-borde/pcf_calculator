import pytest
from app.services.ingestion.models import NormalizedEmissionFactor, ProvenanceMetadata
from app.services.ingestion.validator import DataQualityValidator

def make_sample_factor(**kwargs) -> NormalizedEmissionFactor:
    defaults = {
        "record_id": "TEST_FACTOR_1",
        "name": "Synthetic Steel",
        "category": "Metals",
        "activity_type": "material",
        "physical_dimension": "mass",
        "factor_value": 1.85,
        "factor_unit": "kg CO2e / kg",
        "gas_basis": "CO2e",
        "original_value": 1.85,
        "original_unit": "kg CO2e / kg",
        "source_dataset": "UK_DEFRA",
        "publication_version": "2026",
        "vintage_year": 2026,
        "geography": "GB",
        "provenance": ProvenanceMetadata(
            source_dataset="UK_DEFRA",
            source_filename="test.xlsx",
            row_number=10
        ),
        "validation_status": "VALIDATED"
    }
    defaults.update(kwargs)
    return NormalizedEmissionFactor(**defaults)

def test_data_quality_valid_record():
    validator = DataQualityValidator()
    rec = make_sample_factor()
    v_rec = validator.validate_record(rec)
    assert v_rec.validation_status == "VALIDATED"
    assert len(v_rec.validation_notes) == 0

def test_data_quality_non_numeric():
    validator = DataQualityValidator()
    # Pydantic validates float, but if factor_value is missing or coerced
    rec = make_sample_factor(factor_value=None)
    v_rec = validator.validate_record(rec)
    assert v_rec.validation_status == "REJECTED"
    assert any("REJECTED: Factor value" in n for n in v_rec.validation_notes)

def test_data_quality_unknown_dimension():
    validator = DataQualityValidator()
    rec = make_sample_factor(factor_unit="kg CO2e / fubar", physical_dimension="unknown")
    v_rec = validator.validate_record(rec)
    assert v_rec.validation_status == "REJECTED"
    assert any("unsupported physical dimension" in n for n in v_rec.validation_notes)

def test_data_quality_negative_factor():
    validator = DataQualityValidator()
    rec = make_sample_factor(factor_value=-0.45)
    v_rec = validator.validate_record(rec)
    assert v_rec.validation_status == "REVIEW_REQUIRED"
    assert any("Negative emission factor" in n for n in v_rec.validation_notes)

def test_data_quality_missing_vintage_and_geography():
    validator = DataQualityValidator()
    rec = make_sample_factor(vintage_year=None, geography="")
    v_rec = validator.validate_record(rec)
    assert v_rec.validation_status == "REVIEW_REQUIRED"
    assert any("Missing reference vintage year" in n for n in v_rec.validation_notes)
    assert any("Missing or unknown geography" in n for n in v_rec.validation_notes)

def test_data_quality_duplicate_detection():
    validator = DataQualityValidator()
    rec1 = make_sample_factor(record_id="REC_1")
    rec2 = make_sample_factor(record_id="REC_2") # same signature
    
    records, summary = validator.validate_batch([rec1, rec2])
    assert records[0].validation_status == "VALIDATED"
    assert records[1].validation_status == "REVIEW_REQUIRED"
    assert any("Potential duplicate" in n for n in records[1].validation_notes)
    assert summary["counts"]["VALIDATED"] == 1
    assert summary["counts"]["REVIEW_REQUIRED"] == 1

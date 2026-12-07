from typing import List, Dict, Any, Tuple
from collections import defaultdict
from app.services.ingestion.models import NormalizedEmissionFactor
from app.services.ingestion.units import get_physical_dimension, DIMENSION_BASE_UNITS

class DataQualityValidator:
    """
    Validates normalized emission factor records and classifies them into:
    - VALIDATED: Ready for matching and calculation (standard physical dimensions, valid provenance, plausible values)
    - REVIEW_REQUIRED: Usable with caution/review (e.g. legitimate unsupported service units, proxies, negative factors, archived records, potential duplicates)
    - REJECTED: Unusable (non-numeric, statistical macro-indicators, invalid syntax, missing essential provenance)
    """
    
    def __init__(self):
        self.seen_signatures: Dict[str, str] = {}
        
    def validate_record(self, record: NormalizedEmissionFactor) -> NormalizedEmissionFactor:
        notes = list(record.validation_notes)
        status = record.validation_status
        
        # 1. Non-numeric or missing factor check
        if record.factor_value is None:
            status = "REJECTED"
            notes.append("REJECTED: Factor value is None")
        elif not isinstance(record.factor_value, (int, float)):
            status = "REJECTED"
            notes.append("REJECTED: Factor value is not numeric")
            
        # 2. Physical dimension and unit validation
        dim = get_physical_dimension(record.factor_unit) or record.physical_dimension
        
        if dim == "invalid_unit":
            status = "REJECTED"
            notes.append("REJECTED: Statistical macro-indicator or non-emission factor unit")
        elif not dim or dim == "unknown":
            status = "REJECTED"
            notes.append("REJECTED: Invalid or unsupported physical dimension for unit")
        elif dim.startswith("service_") or dim == "economic":
            # Legitimate service / functional units are not physically invalid, but require review
            if status != "REJECTED":
                status = "REVIEW_REQUIRED"
            notes.append(f"UNSUPPORTED_UNIT: Legitimate service/functional unit '{record.factor_unit}' requires project-specific functional unit definition")
            
        # 3. Source row traceability
        if not record.provenance or not record.provenance.source_filename or record.provenance.row_number is None:
            if status != "REJECTED":
                status = "REVIEW_REQUIRED"
            notes.append("REVIEW_REQUIRED: Missing source row number or traceability in provenance")
            
        # 4. Implausible value checks
        if record.factor_value is not None:
            if record.factor_value < 0:
                if status != "REJECTED":
                    status = "REVIEW_REQUIRED"
                notes.append("REVIEW_REQUIRED: Negative emission factor (verify carbon credit, sequestration, or net negative EoL)")
            elif record.physical_dimension == "mass" and record.factor_value > 100000.0 and record.gas_basis == "CO2e":
                if status != "REJECTED":
                    status = "REVIEW_REQUIRED"
                notes.append(f"REVIEW_REQUIRED: Extremely high factor ({record.factor_value} kg CO2e/kg). Requires engineering verification.")
                
        # 5. Metadata completeness checks (geography, vintage, lifecycle scope)
        if not record.geography or record.geography == "UNKNOWN":
            if status != "REJECTED":
                status = "REVIEW_REQUIRED"
            notes.append("REVIEW_REQUIRED: Missing or unknown geography")
            
        if record.vintage_year is None:
            if status != "REJECTED":
                status = "REVIEW_REQUIRED"
            notes.append("REVIEW_REQUIRED: Missing reference vintage year")
            
        # 6. Archived or historical status checks (e.g. from ADEME or dated factors)
        desc_lower = (record.description or "").lower()
        if "archivé" in desc_lower or "archive" in desc_lower:
            if status != "REJECTED":
                status = "REVIEW_REQUIRED"
            notes.append("REVIEW_REQUIRED: Historical record (Status: Archivé)")
            
        # 7. Duplicate detection
        # Signature: (source_dataset, name, factor_unit, geography, vintage_year, gas_basis)
        sig = f"{record.source_dataset}|{record.name.lower().strip()}|{record.factor_unit}|{record.geography}|{record.vintage_year}|{record.gas_basis}"
        if sig in self.seen_signatures:
            existing_id = self.seen_signatures[sig]
            if existing_id != record.record_id:
                if status != "REJECTED":
                    status = "REVIEW_REQUIRED"
                notes.append(f"REVIEW_REQUIRED: Potential duplicate of record {existing_id}")
        else:
            self.seen_signatures[sig] = record.record_id
            
        # Update record in place
        record.validation_status = status
        record.validation_notes = notes
        return record

    def validate_batch(self, records: List[NormalizedEmissionFactor]) -> Tuple[List[NormalizedEmissionFactor], Dict[str, Any]]:
        self.seen_signatures.clear()
        validated: List[NormalizedEmissionFactor] = []
        counts = {"VALIDATED": 0, "REVIEW_REQUIRED": 0, "REJECTED": 0}
        issues_summary = defaultdict(int)
        
        for rec in records:
            v_rec = self.validate_record(rec)
            validated.append(v_rec)
            counts[v_rec.validation_status] += 1
            for note in v_rec.validation_notes:
                issues_summary[note.split(":")[0]] += 1
                
        summary = {
            "total_evaluated": len(records),
            "counts": counts,
            "issues": dict(issues_summary)
        }
        return validated, summary

import pandas as pd
from typing import List, Optional
from app.services.ingestion.models import NormalizedEmissionFactor
from app.services.ingestion.parsers.base import BaseParser

class CEAParser(BaseParser):
    source_name: str = "INDIA_CEA"
    
    def parse(self, filepath: str, max_rows: Optional[int] = None) -> List[NormalizedEmissionFactor]:
        df = pd.read_excel(filepath, sheet_name="Results")
        records: List[NormalizedEmissionFactor] = []
        
        # Locate the header row containing fiscal year labels dynamically
        year_row_idx = None
        for idx in range(min(len(df), 25)):
            row_str = " ".join([str(x) for x in df.iloc[idx].dropna()])
            if "2025-26" in row_str or "2024-25" in row_str or "Emission Factors" in row_str:
                year_row_idx = idx
                break
                
        if year_row_idx is None:
            year_row_idx = 10 if len(df) > 10 else 0
            
        year_row = df.iloc[year_row_idx]
        
        # Years mapping
        excl_years = {}
        for c in range(len(year_row)):
            if pd.notna(year_row.iloc[c]):
                val_s = str(year_row.iloc[c]).strip()
                if "-" in val_s and len(val_s) == 7: # e.g. 2025-26
                    try:
                        cal_year = int("20" + val_s.split("-")[1])
                        # If in first half of cols, it's excl imports, second half is incl imports
                        if c < 16:
                            excl_years[c] = (val_s, cal_year)
                        else:
                            incl_years = getattr(locals(), 'incl_years', {})
                    except Exception:
                        pass
                        
        incl_years = {}
        for c in range(16, len(year_row)):
            if pd.notna(year_row.iloc[c]):
                val_s = str(year_row.iloc[c]).strip()
                if "-" in val_s and len(val_s) == 7:
                    try:
                        cal_year = int("20" + val_s.split("-")[1])
                        incl_years[c] = (val_s, cal_year)
                    except Exception:
                        pass
                
        # Data rows from row year_row_idx + 1 onwards
        metric_rows = [year_row_idx + 1, year_row_idx + 2, year_row_idx + 3, year_row_idx + 4, year_row_idx + 5]
        
        for r_idx in metric_rows:
            if r_idx >= len(df):
                break
            row = df.iloc[r_idx]
            metric_name_excl = str(row.iloc[2]).strip() if pd.notna(row.iloc[2]) else f"Metric_{r_idx}"
            metric_name_incl = str(row.iloc[16]).strip() if len(row) > 16 and pd.notna(row.iloc[16]) else f"{metric_name_excl} (incl. imports)"
            
            # 1. Excl imports
            for c_idx, (y_label, cal_year) in excl_years.items():
                val = self._safe_float(row.iloc[c_idx])
                if val is not None:
                    # 1 tCO2/MWh = 1 kg CO2/kWh
                    norm_val = val * 1.0
                    prov = self._create_provenance(
                        filepath, "Results", r_idx + 1, f"CEA_EXCL_{metric_name_excl}_{y_label}",
                        "Central Electricity Authority, India", "Version 22.0"
                    )
                    records.append(NormalizedEmissionFactor(
                        record_id=f"CEA_V22_EXCL_{metric_name_excl.replace(' ', '_')}_{cal_year}",
                        name=f"India Grid Electricity - {metric_name_excl} (excl. imports) {y_label}",
                        description=f"CO2 Baseline Database for the Indian Power Sector ({metric_name_excl}, FY {y_label})",
                        category="Electricity / Grid",
                        activity_type="electricity",
                        physical_dimension="energy",
                        factor_value=norm_val,
                        factor_unit="kg CO2 / kWh",
                        gas_basis="CO2",
                        original_value=val,
                        original_unit="tCO2 / MWh",
                        source_dataset=self.source_name,
                        publication_version="Version 22.0",
                        vintage_year=cal_year,
                        geography="IN",
                        geographic_scope="National Grid (India)",
                        technology_scope="Grid Mix (excl. imports)",
                        lifecycle_scope="Scope 2 (Generation)",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=["1 tCO2/MWh is mathematically equivalent to 1 kg CO2/kWh"]
                    ))
                    
            # 2. Incl imports
            for c_idx, (y_label, cal_year) in incl_years.items():
                val = self._safe_float(row.iloc[c_idx])
                if val is not None:
                    norm_val = val * 1.0
                    prov = self._create_provenance(
                        filepath, "Results", r_idx + 1, f"CEA_INCL_{metric_name_incl}_{y_label}",
                        "Central Electricity Authority, India", "Version 22.0"
                    )
                    records.append(NormalizedEmissionFactor(
                        record_id=f"CEA_V22_INCL_{metric_name_incl.replace(' ', '_')}_{cal_year}",
                        name=f"India Grid Electricity - {metric_name_incl} (incl. imports) {y_label}",
                        description=f"CO2 Baseline Database for the Indian Power Sector ({metric_name_incl}, FY {y_label})",
                        category="Electricity / Grid",
                        activity_type="electricity",
                        physical_dimension="energy",
                        factor_value=norm_val,
                        factor_unit="kg CO2 / kWh",
                        gas_basis="CO2",
                        original_value=val,
                        original_unit="tCO2 / MWh",
                        source_dataset=self.source_name,
                        publication_version="Version 22.0",
                        vintage_year=cal_year,
                        geography="IN",
                        geographic_scope="National Grid (India)",
                        technology_scope="Grid Mix (incl. imports)",
                        lifecycle_scope="Scope 2 (Generation)",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=["1 tCO2/MWh is mathematically equivalent to 1 kg CO2/kWh"]
                    ))
                    
            if max_rows and len(records) >= max_rows:
                break
                
        return records[:max_rows] if max_rows else records

import pandas as pd
from typing import List, Optional
from app.services.ingestion.models import NormalizedEmissionFactor
from app.services.ingestion.parsers.base import BaseParser
from app.services.ingestion.units import normalize_emission_factor_value_and_unit, get_physical_dimension

class DEFRAParser(BaseParser):
    source_name: str = "UK_DEFRA"
    
    def parse(self, filepath: str, max_rows: Optional[int] = None) -> List[NormalizedEmissionFactor]:
        # Read from 'Factors by Category' sheet
        # Headers are on row 5 (0-indexed row 4)
        df_raw = pd.read_excel(filepath, sheet_name="Factors by Category", skiprows=4, nrows=max_rows)
        
        # Verify columns or extract header row
        col_names = [str(c).strip() for c in df_raw.columns]
        if 'ID' in col_names and any('Factor' in c for c in col_names):
            headers = col_names
            df = df_raw.copy()
        else:
            headers = [str(c).strip() for c in df_raw.iloc[0]]
            df = df_raw.iloc[1:].copy()
        
        id_idx = next((i for i, h in enumerate(headers) if h == 'ID'), 0)
        scope_idx = next((i for i, h in enumerate(headers) if h == 'Scope'), 1)
        l1_idx = next((i for i, h in enumerate(headers) if h == 'Level 1'), 2)
        l2_idx = next((i for i, h in enumerate(headers) if h == 'Level 2'), 3)
        l3_idx = next((i for i, h in enumerate(headers) if h == 'Level 3'), 4)
        l4_idx = next((i for i, h in enumerate(headers) if h == 'Level 4'), 5)
        col_text_idx = next((i for i, h in enumerate(headers) if 'Column Text' in h), 6)
        uom_idx = next((i for i, h in enumerate(headers) if h == 'UOM'), 7)
        ghg_unit_idx = next((i for i, h in enumerate(headers) if 'GHG/Unit' in h), 8)
        factor_idx = next((i for i, h in enumerate(headers) if 'Factor' in h), 9)
        
        records: List[NormalizedEmissionFactor] = []
        
        for row_idx, row in df.iterrows():
            factor_val = self._safe_float(row.iloc[factor_idx])
            if factor_val is None:
                continue
                
            orig_id = str(row.iloc[id_idx]).strip() if pd.notna(row.iloc[id_idx]) else f"defra_row_{row_idx}"
            scope = str(row.iloc[scope_idx]).strip() if pd.notna(row.iloc[scope_idx]) else "Scope 3"
            
            # Combine levels into descriptive activity name
            name_parts = []
            for idx in [l1_idx, l2_idx, l3_idx, l4_idx, col_text_idx]:
                if idx < len(row) and pd.notna(row.iloc[idx]):
                    val_str = str(row.iloc[idx]).strip()
                    if val_str and val_str not in name_parts:
                        name_parts.append(val_str)
                        
            activity_name = " - ".join(name_parts) if name_parts else f"DEFRA Factor {orig_id}"
            category = str(row.iloc[l1_idx]).strip() if pd.notna(row.iloc[l1_idx]) else "General"
            
            uom = str(row.iloc[uom_idx]).strip() if pd.notna(row.iloc[uom_idx]) else "unit"
            ghg_type = str(row.iloc[ghg_unit_idx]).strip() if pd.notna(row.iloc[ghg_unit_idx]) else "kg CO2e"
            
            # Gas basis detection
            gas_basis = "CO2e"
            if "CO2e" in ghg_type:
                gas_basis = "CO2e"
            elif "CO2" in ghg_type:
                gas_basis = "CO2"
            elif "CH4" in ghg_type:
                gas_basis = "CH4"
            elif "N2O" in ghg_type:
                gas_basis = "N2O"
                
            raw_unit = f"{ghg_type} / {uom}"
            norm_val, norm_unit, dimension, note = normalize_emission_factor_value_and_unit(factor_val, uom, gas_basis)
            
            # Map activity type
            cat_lower = category.lower()
            if "material" in cat_lower:
                act_type = "material"
            elif "electricity" in cat_lower:
                act_type = "electricity"
            elif "fuel" in cat_lower:
                act_type = "fuel"
            elif "freight" in cat_lower or "travel" in cat_lower or "vehicle" in cat_lower:
                act_type = "transport"
            elif "waste" in cat_lower:
                act_type = "waste"
            else:
                act_type = "process"
                
            provenance = self._create_provenance(
                filepath=filepath,
                sheet_or_table="Factors by Category",
                row_num=int(row_idx) + 5, # row in original excel
                original_id=orig_id,
                publisher="UK DESNZ / DEFRA",
                pub_version="2026"
            )
            
            record = NormalizedEmissionFactor(
                record_id=f"DEFRA_2026_{orig_id}",
                name=activity_name,
                description=f"Scope: {scope} | Hierarchy: {' > '.join(name_parts[:3])}",
                category=category,
                activity_type=act_type,
                physical_dimension=dimension,
                factor_value=norm_val,
                factor_unit=norm_unit,
                gas_basis=gas_basis,
                original_value=factor_val,
                original_unit=raw_unit,
                source_dataset=self.source_name,
                publication_version="2026",
                vintage_year=2026,
                geography="GB",
                geographic_scope="United Kingdom",
                lifecycle_scope=scope,
                provenance=provenance,
                validation_status="VALIDATED" if dimension != "unknown" else "REVIEW_REQUIRED",
                validation_notes=[note] if note else []
            )
            records.append(record)
            
        return records

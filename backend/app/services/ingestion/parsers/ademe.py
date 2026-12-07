import pandas as pd
from typing import List, Optional
from app.services.ingestion.models import NormalizedEmissionFactor
from app.services.ingestion.parsers.base import BaseParser
from app.services.ingestion.units import normalize_emission_factor_value_and_unit, get_physical_dimension

class ADEMEParser(BaseParser):
    source_name: str = "ADEME_BASE_CARBONE"
    
    def parse(self, filepath: str, max_rows: Optional[int] = None) -> List[NormalizedEmissionFactor]:
        # ADEME Base Carbone CSV is semicolon-separated, latin1 encoded
        try:
            df = pd.read_csv(filepath, sep=';', encoding='latin1', nrows=max_rows, low_memory=False)
        except Exception:
            df = pd.read_csv(filepath, sep=';', encoding='utf-8', nrows=max_rows, low_memory=False)
            
        cols = list(df.columns)
        id_col = next((c for c in cols if "Identifiant" in c), None)
        status_col = next((c for c in cols if "Statut" in c), None)
        name_fr_col = next((c for c in cols if "Nom base fran" in c), None)
        name_en_col = next((c for c in cols if "Nom base ang" in c), None)
        attr_fr_col = next((c for c in cols if "Nom attribut fran" in c), None)
        attr_en_col = next((c for c in cols if "Nom attribut ang" in c), None)
        boundary_col = next((c for c in cols if "Nom fronti" in c), None)
        cat_col = next((c for c in cols if "Code de la cat" in c), None)
        unit_fr_col = next((c for c in cols if "Unit" in c and "fran" in c), None)
        unit_en_col = next((c for c in cols if "Unit" in c and "ang" in c), None)
        val_col = next((c for c in cols if "Total poste non" in c), None)
        geo_col = next((c for c in cols if "Localisation g" in c), None)
        validity_col = next((c for c in cols if "P" in c and "riode de validit" in c), None)
        mod_date_col = next((c for c in cols if "Date de modification" in c), None)
        source_col = next((c for c in cols if c == "Source" or "Source" in c), None)
        
        records: List[NormalizedEmissionFactor] = []
        
        for row_idx, row in df.iterrows():
            if val_col is None:
                break
                
            raw_val_str = row[val_col]
            factor_val = self._safe_float(raw_val_str)
            if factor_val is None:
                continue
                
            orig_id = str(row[id_col]).strip() if id_col and pd.notna(row[id_col]) else f"ademe_row_{row_idx}"
            status = str(row[status_col]).strip() if status_col and pd.notna(row[status_col]) else "Inconnu"
            
            # Prefer English name when available, fallback to French
            name_en = str(row[name_en_col]).strip() if name_en_col and pd.notna(row[name_en_col]) else ""
            name_fr = str(row[name_fr_col]).strip() if name_fr_col and pd.notna(row[name_fr_col]) else ""
            
            attr_en = str(row[attr_en_col]).strip() if attr_en_col and pd.notna(row[attr_en_col]) else ""
            attr_fr = str(row[attr_fr_col]).strip() if attr_fr_col and pd.notna(row[attr_fr_col]) else ""
            
            # Clean string quotes and leading tabs
            name_en = name_en.replace('"', '').strip()
            name_fr = name_fr.replace('"', '').strip()
            
            if name_en and attr_en:
                primary_name = f"{name_en} ({attr_en})"
            elif name_en:
                primary_name = name_en
            elif name_fr and attr_fr:
                primary_name = f"{name_fr} ({attr_fr})"
            elif name_fr:
                primary_name = name_fr
            else:
                primary_name = f"ADEME Factor {orig_id}"
                
            boundary = str(row[boundary_col]).strip() if boundary_col and pd.notna(row[boundary_col]) else "Cradle-to-Gate"
            category = str(row[cat_col]).strip() if cat_col and pd.notna(row[cat_col]) else "Various"
            geo = str(row[geo_col]).strip() if geo_col and pd.notna(row[geo_col]) else "France"
            
            # Map country code
            geo_code = "FR"
            if "europe" in geo.lower():
                geo_code = "EU"
            elif "monde" in geo.lower() or "world" in geo.lower():
                geo_code = "GLO"
                
            raw_unit = str(row[unit_en_col]) if unit_en_col and pd.notna(row[unit_en_col]) else (
                str(row[unit_fr_col]) if unit_fr_col and pd.notna(row[unit_fr_col]) else "unknown"
            )
            
            # Extract denominator from unit like "kgCO2e/kg (net weight)" -> "kg"
            denom_part = raw_unit.split("/")[-1].split("(")[0].strip() if "/" in raw_unit else raw_unit
            if "de poids net" in denom_part:
                denom_part = "kg"
                
            norm_val, norm_unit, dimension, note = normalize_emission_factor_value_and_unit(factor_val, denom_part, "CO2e")
            
            # Extract year from date/validity
            vintage = 2023
            if validity_col and pd.notna(row[validity_col]):
                try:
                    vintage = int(str(row[validity_col]).split("/")[-1])
                except Exception:
                    pass
            elif mod_date_col and pd.notna(row[mod_date_col]):
                try:
                    vintage = int(str(row[mod_date_col]).split("/")[-1])
                except Exception:
                    pass
                    
            # Map activity type
            cat_lower = category.lower()
            if "biens" in cat_lower or "mati" in cat_lower or "produit" in cat_lower:
                act_type = "material"
            elif "electricit" in cat_lower or "energie" in cat_lower or "combustible" in cat_lower:
                act_type = "electricity" if "electricit" in cat_lower else "fuel"
            elif "transport" in cat_lower or "fret" in cat_lower:
                act_type = "transport"
            elif "dechet" in cat_lower or "fin de vie" in cat_lower:
                act_type = "waste"
            else:
                act_type = "process"
                
            provenance = self._create_provenance(
                filepath=filepath,
                sheet_or_table="Base_Carbone_V23.6",
                row_num=int(row_idx) + 2,
                original_id=orig_id,
                publisher="ADEME",
                pub_version="V23.6"
            )
            
            record = NormalizedEmissionFactor(
                record_id=f"ADEME_V23.6_{orig_id}_R{int(row_idx) + 2}",
                name=primary_name,
                description=f"Status: {status} | Boundary: {boundary} | Category: {category}",
                category=category.split(">")[-1].strip() if ">" in category else category,
                activity_type=act_type,
                physical_dimension=dimension,
                factor_value=norm_val,
                factor_unit=norm_unit,
                gas_basis="CO2e",
                original_value=factor_val,
                original_unit=raw_unit,
                source_dataset=self.source_name,
                publication_version="V23.6",
                vintage_year=vintage,
                geography=geo_code,
                geographic_scope=geo,
                lifecycle_scope=boundary,
                provenance=provenance,
                validation_status="VALIDATED" if dimension != "unknown" and status != "Archivé" else "REVIEW_REQUIRED",
                validation_notes=[f"Status: {status}"] + ([note] if note else [])
            )
            records.append(record)
            
        return records

import pandas as pd
from typing import List, Optional
from app.services.ingestion.models import NormalizedEmissionFactor
from app.services.ingestion.parsers.base import BaseParser
from app.services.ingestion.units import normalize_emission_factor_value_and_unit, get_physical_dimension

class EPAParser(BaseParser):
    source_name: str = "US_EPA"
    
    def parse(self, filepath: str, max_rows: Optional[int] = None) -> List[NormalizedEmissionFactor]:
        df = pd.read_excel(filepath, sheet_name="Emission Factors Hub")
        records: List[NormalizedEmissionFactor] = []
        
        # 1. Parse Table 1: Stationary Combustion (rows 12 to 98)
        # 2. Parse Table 2: Mobile Combustion CO2 (rows 101 to 120)
        # 3. Parse Table 6: Electricity (rows 335 to 390)
        # 4. Parse Table 7: Steam & Heat (rows 407 to 414)
        # 5. Parse Table 8: Transport (rows 420 to 428)
        # 6. Parse Table 9: Waste & End of Life (rows 433 to 495)
        
        current_table = ""
        current_headers = []
        
        for idx in range(len(df)):
            if max_rows and len(records) >= max_rows:
                break
                
            row = df.iloc[idx]
            # Table markers can appear in col 0, 1, or 2
            cell_0 = str(row.iloc[0]).strip() if len(row) > 0 and pd.notna(row.iloc[0]) else ""
            cell_1 = str(row.iloc[1]).strip() if len(row) > 1 and pd.notna(row.iloc[1]) else ""
            cell_2 = str(row.iloc[2]).strip() if len(row) > 2 and pd.notna(row.iloc[2]) else ""
            row_header_text = f"{cell_0} {cell_1} {cell_2}".strip()
            
            # Detect table transitions (check multi-digit table numbers first)
            if "Table 12" in row_header_text or "Table 11" in row_header_text:
                current_table = "Table 11-12: GWP"
                continue
            elif "Table 10" in row_header_text:
                current_table = "Table 10: Travel and Commuting"
                continue
            elif "Table 9" in row_header_text:
                current_table = "Table 9: Waste and End of Life"
                continue
            elif "Table 8" in row_header_text:
                current_table = "Table 8: Transportation and Distribution"
                continue
            elif "Table 7" in row_header_text:
                current_table = "Table 7: Steam and Heat"
                continue
            elif "Table 6" in row_header_text:
                current_table = "Table 6: Electricity"
                continue
            elif "Table 3" in row_header_text or "Table 4" in row_header_text or "Table 5" in row_header_text:
                current_table = "Table 3-5: Mobile Non-CO2"
                continue
            elif "Table 2" in row_header_text:
                current_table = "Table 2: Mobile Combustion CO2"
                continue
            elif "Table 1" in row_header_text:
                current_table = "Table 1: Stationary Combustion"
                continue
                
            # Process rows depending on current table
            if "Table 1:" in current_table:
                # Col 2: Fuel Type, Col 4: kg CO2 per mmBtu
                fuel_name = cell_2
                val_per_mmbtu = self._safe_float(row.iloc[4]) if len(row) > 4 else None
                if fuel_name and val_per_mmbtu is not None and "fuel type" not in fuel_name.lower() and "combustion" not in fuel_name.lower() and "heat content" not in fuel_name.lower():
                    # 1 kg CO2 / mmBtu = 1 / 293.07107 kg CO2 / kWh
                    norm_val = val_per_mmbtu / 293.07107
                    norm_unit = "kg CO2 / kWh"
                    prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, f"T1_{fuel_name}", "US EPA", "2025")
                    records.append(NormalizedEmissionFactor(
                        record_id=f"EPA_2025_T1_{len(records)}",
                        name=f"{fuel_name} (Stationary Combustion)",
                        description=f"Stationary fuel combustion emission factor for {fuel_name}",
                        category="Fuel / Stationary Combustion",
                        activity_type="fuel",
                        physical_dimension="energy",
                        factor_value=norm_val,
                        factor_unit=norm_unit,
                        gas_basis="CO2",
                        original_value=val_per_mmbtu,
                        original_unit="kg CO2 / mmBtu",
                        source_dataset=self.source_name,
                        publication_version="2025",
                        vintage_year=2025,
                        geography="US",
                        geographic_scope="United States",
                        lifecycle_scope="Combustion (Scope 1)",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=["Normalized from mmBtu (293.07107 kWh)"]
                    ))

            elif "Table 2:" in current_table:
                # Col 2: Fuel Type, Col 3: kg CO2 per unit, Col 4: Unit (gallon, scf)
                fuel_name = cell_2
                val = self._safe_float(row.iloc[3]) if len(row) > 3 else None
                unit = str(row.iloc[4]).strip() if len(row) > 4 and pd.notna(row.iloc[4]) else ""
                
                if fuel_name and val is not None and unit and "fuel type" not in fuel_name.lower() and "unit" not in fuel_name.lower():
                    norm_val, norm_unit, dim, note = normalize_emission_factor_value_and_unit(val, unit, "CO2")
                    prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, f"T2_{fuel_name}", "US EPA", "2025")
                    records.append(NormalizedEmissionFactor(
                        record_id=f"EPA_2025_T2_{len(records)}",
                        name=f"{fuel_name} (Mobile Combustion)",
                        description=f"US EPA Mobile Combustion Factor for {fuel_name}",
                        category="Fuel / Mobile Combustion",
                        activity_type="fuel",
                        physical_dimension=dim,
                        factor_value=norm_val,
                        factor_unit=norm_unit,
                        gas_basis="CO2",
                        original_value=val,
                        original_unit=f"kg CO2 / {unit}",
                        source_dataset=self.source_name,
                        publication_version="2025",
                        vintage_year=2025,
                        geography="US",
                        geographic_scope="United States",
                        lifecycle_scope="Combustion (Scope 1)",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=[note] if note else []
                    ))
                    
            elif "Table 6:" in current_table:
                # Col 2: eGRID Subregion Acronym, Col 3: Subregion Name, Col 4: lb CO2 / MWh
                subregion_code = cell_2
                subregion_name = str(row.iloc[3]).strip() if len(row) > 3 and pd.notna(row.iloc[3]) else ""
                val_lb_mwh = self._safe_float(row.iloc[4]) if len(row) > 4 else None
                
                if subregion_code and val_lb_mwh is not None and "subregion" not in subregion_code.lower() and "egrid" not in subregion_code.lower():
                    # 1 lb CO2 / MWh = 0.45359237 kg / 1000 kWh = 0.00045359237 kg CO2 / kWh
                    norm_val = val_lb_mwh * 0.45359237 / 1000.0
                    norm_unit = "kg CO2 / kWh"
                    prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, f"T6_{subregion_code}", "US EPA", "2025")
                    records.append(NormalizedEmissionFactor(
                        record_id=f"EPA_2025_EGRID_{subregion_code}",
                        name=f"Electricity - eGRID Subregion {subregion_code} ({subregion_name})",
                        description=f"eGRID Total Output Emission Rate for {subregion_name}",
                        category="Electricity / Grid",
                        activity_type="electricity",
                        physical_dimension="energy",
                        factor_value=norm_val,
                        factor_unit=norm_unit,
                        gas_basis="CO2",
                        original_value=val_lb_mwh,
                        original_unit="lb CO2 / MWh",
                        source_dataset=self.source_name,
                        publication_version="2025",
                        vintage_year=2025,
                        geography="US",
                        geographic_scope=f"eGRID {subregion_code}",
                        lifecycle_scope="Scope 2 (Generation)",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=["Converted from lb CO2/MWh using 0.45359237/1000"]
                    ))
                    
            elif "Table 7:" in current_table:
                # Col 2: Steam and Heat, Col 3: kg CO2 / mmBtu (66.33)
                item_name = cell_2
                val_mmbtu = self._safe_float(row.iloc[3]) if len(row) > 3 else None
                if item_name and val_mmbtu is not None and "notes" not in item_name.lower() and "emission" not in item_name.lower():
                    norm_val = val_mmbtu / 293.07107
                    prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, "T7_SteamHeat", "US EPA", "2025")
                    records.append(NormalizedEmissionFactor(
                        record_id=f"EPA_2025_T7_{len(records)}",
                        name="Purchased Steam and Heat",
                        description="US EPA Factor for Purchased Steam and Heat",
                        category="Steam and Heat",
                        activity_type="steam_heat",
                        physical_dimension="energy",
                        factor_value=norm_val,
                        factor_unit="kg CO2 / kWh",
                        gas_basis="CO2",
                        original_value=val_mmbtu,
                        original_unit="kg CO2 / mmBtu",
                        source_dataset=self.source_name,
                        publication_version="2025",
                        vintage_year=2025,
                        geography="US",
                        geographic_scope="United States",
                        lifecycle_scope="Scope 2",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=["Normalized from mmBtu (293.07107 kWh)"]
                    ))

            elif "Table 8:" in current_table:
                # Col 2: Vehicle Type, Col 3: CO2 factor, Col 6: Units
                veh_name = cell_2
                val = self._safe_float(row.iloc[3]) if len(row) > 3 else None
                unit = str(row.iloc[6]).strip() if len(row) > 6 and pd.notna(row.iloc[6]) else ""
                
                if veh_name and val is not None and unit and "vehicle" not in veh_name.lower():
                    norm_val, norm_unit, dim, note = normalize_emission_factor_value_and_unit(val, unit, "CO2")
                    prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, f"T8_{veh_name}", "US EPA", "2025")
                    records.append(NormalizedEmissionFactor(
                        record_id=f"EPA_2025_T8_{len(records)}",
                        name=f"Freight Transport - {veh_name}",
                        description=f"Scope 3 Freight and Transport: {veh_name}",
                        category="Transportation / Freight",
                        activity_type="transport",
                        physical_dimension=dim,
                        factor_value=norm_val,
                        factor_unit=norm_unit,
                        gas_basis="CO2",
                        original_value=val,
                        original_unit=f"kg CO2 / {unit}",
                        source_dataset=self.source_name,
                        publication_version="2025",
                        vintage_year=2025,
                        geography="US",
                        geographic_scope="United States",
                        lifecycle_scope="Scope 3 (Category 4 & 9)",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=[note] if note else []
                    ))
                    
            elif "Table 9:" in current_table:
                # Col 2: Material, Col 3: Recycled, Col 4: Landfilled, Col 5: Combusted, Col 6: Composted
                # Unit: Metric Tons CO2e / Short Ton Material
                mat_name = cell_2
                val_recycle = self._safe_float(row.iloc[3]) if len(row) > 3 else None
                val_landfill = self._safe_float(row.iloc[4]) if len(row) > 4 else None
                val_combust = self._safe_float(row.iloc[5]) if len(row) > 5 else None
                
                if mat_name and (val_landfill is not None or val_recycle is not None or val_combust is not None) and "material" not in mat_name.lower() and "waste" not in mat_name.lower():
                    # 1 Metric Ton CO2e / Short Ton = 1000 kg CO2e / 907.18474 kg = 1.10231 kg CO2e / kg
                    if val_landfill is not None:
                        norm_val = (val_landfill * 1000.0) / 907.18474
                        prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, f"T9_Landfill_{mat_name}", "US EPA", "2025")
                        records.append(NormalizedEmissionFactor(
                            record_id=f"EPA_2025_EOL_LANDFILL_{len(records)}",
                            name=f"End of Life - {mat_name} (Landfilled)",
                            description=f"Waste Treatment of {mat_name} via Landfill",
                            category="Waste / End of Life",
                            activity_type="waste",
                            physical_dimension="mass",
                            factor_value=norm_val,
                            factor_unit="kg CO2e / kg",
                            gas_basis="CO2e",
                            original_value=val_landfill,
                            original_unit="Metric Tons CO2e / Short Ton",
                            source_dataset=self.source_name,
                            publication_version="2025",
                            vintage_year=2025,
                            geography="US",
                            geographic_scope="United States",
                            lifecycle_scope="End-of-Life",
                            provenance=prov,
                            validation_status="VALIDATED",
                            validation_notes=["Normalized from Metric Tons CO2e / Short Ton to kg CO2e / kg"]
                        ))
                    if val_recycle is not None:
                        norm_val = (val_recycle * 1000.0) / 907.18474
                        prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, f"T9_Recycle_{mat_name}", "US EPA", "2025")
                        records.append(NormalizedEmissionFactor(
                            record_id=f"EPA_2025_EOL_RECYCLE_{len(records)}",
                            name=f"End of Life - {mat_name} (Recycled)",
                            description=f"Waste Treatment of {mat_name} via Recycling",
                            category="Waste / End of Life",
                            activity_type="waste",
                            physical_dimension="mass",
                            factor_value=norm_val,
                            factor_unit="kg CO2e / kg",
                            gas_basis="CO2e",
                            original_value=val_recycle,
                            original_unit="Metric Tons CO2e / Short Ton",
                            source_dataset=self.source_name,
                            publication_version="2025",
                            vintage_year=2025,
                            geography="US",
                            geographic_scope="United States",
                            lifecycle_scope="End-of-Life",
                            provenance=prov,
                            validation_status="VALIDATED",
                            validation_notes=["Normalized from Metric Tons CO2e / Short Ton to kg CO2e / kg"]
                        ))

            elif "Table 10:" in current_table:
                # Col 2: Vehicle Type, Col 3: CO2 Factor, Col 6: Units
                veh_name = cell_2
                val = self._safe_float(row.iloc[3]) if len(row) > 3 else None
                unit = str(row.iloc[6]).strip() if len(row) > 6 and pd.notna(row.iloc[6]) else ""
                
                if veh_name and val is not None and unit and "vehicle" not in veh_name.lower():
                    norm_val, norm_unit, dim, note = normalize_emission_factor_value_and_unit(val, unit, "CO2")
                    prov = self._create_provenance(filepath, "Emission Factors Hub", idx + 1, f"T10_{veh_name}", "US EPA", "2025")
                    records.append(NormalizedEmissionFactor(
                        record_id=f"EPA_2025_T10_{len(records)}",
                        name=f"Business Travel & Commuting - {veh_name}",
                        description=f"Scope 3 Travel and Commuting: {veh_name}",
                        category="Transportation / Passenger",
                        activity_type="transport",
                        physical_dimension=dim,
                        factor_value=norm_val,
                        factor_unit=norm_unit,
                        gas_basis="CO2",
                        original_value=val,
                        original_unit=f"kg CO2 / {unit}",
                        source_dataset=self.source_name,
                        publication_version="2025",
                        vintage_year=2025,
                        geography="US",
                        geographic_scope="United States",
                        lifecycle_scope="Scope 3 (Category 6 & 7)",
                        provenance=prov,
                        validation_status="VALIDATED",
                        validation_notes=[note] if note else []
                    ))
                    
        return records

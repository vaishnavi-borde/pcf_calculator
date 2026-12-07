import os
import pytest
import pandas as pd
from app.services.ingestion.parsers.defra import DEFRAParser
from app.services.ingestion.parsers.ademe import ADEMEParser
from app.services.ingestion.parsers.epa import EPAParser
from app.services.ingestion.parsers.cea import CEAParser

@pytest.fixture
def synthetic_defra_file(tmp_path):
    """Creates a small synthetic DEFRA Excel fixture for isolated parser testing."""
    file_path = tmp_path / "synthetic_defra.xlsx"
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        # Sheet 1: Front page
        pd.DataFrame({"Title": ["UK GHG Factors"]}).to_excel(writer, sheet_name="Front page", index=False)
        
        # Sheet 2: Factors by Category
        # Row 1-4: Header descriptions / blank
        # Row 5: Column headers
        # Row 6+: Data
        header_data = [
            ["Description 1", "", "", "", "", "", "", "", "", ""],
            ["Description 2", "", "", "", "", "", "", "", "", ""],
            ["", "", "", "", "", "", "", "", "", ""],
            ["", "", "", "", "", "", "", "", "", ""],
            ["ID", "Scope", "Level 1", "Level 2", "Level 3", "Level 4", "Column Text", "UOM", "GHG/Unit", "GHG Conversion Factor 2026"],
            ["DEFRA_SYNTH_1", "Scope 1", "Fuels", "Gaseous fuels", "Natural gas", "", "Gross CV", "kWh", "kg CO2e", 0.18254],
            ["DEFRA_SYNTH_2", "Scope 3", "Material use", "Metals", "Steel", "", "Primary material production", "tonnes", "kg CO2e", 1850.5]
        ]
        pd.DataFrame(header_data).to_excel(writer, sheet_name="Factors by Category", header=False, index=False)
    return str(file_path)

@pytest.fixture
def synthetic_ademe_file(tmp_path):
    """Creates a small synthetic ADEME CSV fixture with semicolon delimiter and latin1 encoding."""
    file_path = tmp_path / "synthetic_ademe.csv"
    content = (
        "Type Ligne;Identifiant de l'élément;Statut de l'élément;Nom base français;Nom base anglais;"
        "Nom attribut français;Nom attribut anglais;Nom frontière français;Nom frontière anglais;"
        "Code de la catégorie;Unité français;Unité anglais;Total poste non décomposé;Localisation géographique;"
        "Période de validité;Date de modification\n"
        "Elément;SYNTH_34001;Validé générique;Acier primaire;Primary steel;Poutres;Beams;"
        "Berceau à la porte;Cradle-to-Gate;Matériaux > Métaux;kgCO2e/kg;kgCO2e/kg;2,15;France continentale;31/12/2024;15/05/2024\n"
        "Elément;SYNTH_34002;Validé générique;Electricité réseau;Grid electricity;Moyenne;Average;"
        "Production;Generation;Energie > Electricité;kgCO2e/kWh;kgCO2e/kWh;0,052;France continentale;31/12/2024;15/05/2024\n"
    )
    with open(file_path, "w", encoding="latin1") as f:
        f.write(content)
    return str(file_path)

@pytest.fixture
def synthetic_cea_file(tmp_path):
    """Creates a small synthetic CEA Excel fixture with fiscal year results."""
    file_path = tmp_path / "synthetic_cea.xlsx"
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        # Build 16 rows
        rows = [[""] * 27 for _ in range(16)]
        # Row 10 has years
        rows[10][2] = "Emission Factors (tCO2/MWh) (excl. Imports)"
        rows[10][13] = "2024-25"
        rows[10][14] = "2025-26"
        rows[10][16] = "Emission Factors (tCO2/MWh) (incl. Imports)"
        rows[10][25] = "2024-25"
        rows[10][26] = "2025-26"
        
        # Row 11: Weighted Average
        rows[11][2] = "Weighted Average Emission Rate"
        rows[11][13] = 0.83365
        rows[11][14] = 0.82261
        rows[11][16] = "Weighted Average Emission Rate (incl. imports)"
        rows[11][25] = 0.83082
        rows[11][26] = 0.81823
        
        # Row 12: Weighted Average Grid Emission Rate (Incl. RES)
        rows[12][2] = "Weighted Average Grid Emission Rate (Incl. RES)"
        rows[12][13] = 0.71214
        rows[12][14] = 0.67803
        rows[12][16] = "Weighted Average Grid Emission Rate (Incl. RES) (incl. imports)"
        rows[12][25] = 0.71010
        rows[12][26] = 0.67510
        
        pd.DataFrame(rows).to_excel(writer, sheet_name="Results", header=False, index=False)
    return str(file_path)

@pytest.fixture
def synthetic_epa_file(tmp_path):
    """Creates a small synthetic EPA Excel fixture with multiple tables."""
    file_path = tmp_path / "synthetic_epa.xlsx"
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        rows = [[""] * 10 for _ in range(450)]
        # Table 1: Stationary Combustion
        rows[10][1] = "Table 1"
        rows[10][2] = "Stationary Combustion"
        rows[14][2] = "Anthracite"
        rows[14][4] = 103.69
        
        # Table 2: Mobile Combustion
        rows[99][1] = "Table 2"
        rows[99][2] = "Mobile Combustion CO2"
        rows[102][2] = "Diesel Fuel"
        rows[102][3] = 10.21
        rows[102][4] = "gallon"
        
        # Table 6: Electricity
        rows[332][1] = "Table 6"
        rows[332][2] = "Electricity"
        rows[337][2] = "CAMX"
        rows[337][3] = "WECC California"
        rows[337][4] = 436.655
        
        # Table 9: Waste
        rows[430][1] = "Table 9"
        rows[430][2] = "Scope 3 Category 5: Waste"
        rows[434][2] = "Aluminum Cans"
        rows[434][3] = 0.06
        rows[434][4] = 0.02
        
        pd.DataFrame(rows).to_excel(writer, sheet_name="Emission Factors Hub", header=False, index=False)
    return str(file_path)

def test_defra_parser_synthetic(synthetic_defra_file):
    parser = DEFRAParser()
    factors = parser.parse(synthetic_defra_file)
    
    assert len(factors) == 2
    
    f1 = factors[0]
    assert f1.record_id == "DEFRA_2026_DEFRA_SYNTH_1"
    assert "Natural gas" in f1.name
    assert f1.factor_value == pytest.approx(0.18254)
    assert f1.factor_unit == "kg CO2e / kWh"
    assert f1.physical_dimension == "energy"
    assert f1.geography == "GB"
    assert f1.vintage_year == 2026
    assert f1.provenance.source_dataset == "UK_DEFRA"
    assert f1.provenance.row_number in [5, 6]
    
    f2 = factors[1]
    assert f2.record_id == "DEFRA_2026_DEFRA_SYNTH_2"
    assert "Steel" in f2.name
    # 1850.5 kg CO2e / tonne = 1.8505 kg CO2e / kg
    assert f2.factor_value == pytest.approx(1.8505)
    assert f2.factor_unit == "kg CO2e / kg"
    assert f2.physical_dimension == "mass"
    assert f2.original_value == 1850.5
    assert f2.original_unit == "kg CO2e / tonnes"

def test_ademe_parser_synthetic(synthetic_ademe_file):
    parser = ADEMEParser()
    factors = parser.parse(synthetic_ademe_file)
    
    assert len(factors) == 2
    
    f1 = factors[0]
    assert f1.record_id.startswith("ADEME_V23.6_SYNTH_34001")
    assert "Primary steel" in f1.name
    assert f1.factor_value == pytest.approx(2.15)
    assert f1.factor_unit == "kg CO2e / kg"
    assert f1.physical_dimension == "mass"
    assert f1.geography == "FR"
    assert f1.provenance.source_dataset == "ADEME_BASE_CARBONE"
    
    f2 = factors[1]
    assert f2.record_id.startswith("ADEME_V23.6_SYNTH_34002")
    assert "Grid electricity" in f2.name
    assert f2.factor_value == pytest.approx(0.052)
    assert f2.factor_unit == "kg CO2e / kWh"
    assert f2.physical_dimension == "energy"

def test_cea_parser_synthetic(synthetic_cea_file):
    parser = CEAParser()
    factors = parser.parse(synthetic_cea_file)
    
    assert len(factors) > 0
    # 1 tCO2/MWh = 1 kg CO2/kWh
    f_excl = next(f for f in factors if "excl. imports" in f.name and f.vintage_year == 2026 and "Weighted Average Emission Rate" in f.name)
    assert f_excl.factor_value == pytest.approx(0.82261)
    assert f_excl.factor_unit == "kg CO2 / kWh"
    assert f_excl.original_unit == "tCO2 / MWh"
    assert f_excl.geography == "IN"
    assert f_excl.provenance.source_dataset == "INDIA_CEA"

def test_epa_parser_synthetic(synthetic_epa_file):
    parser = EPAParser()
    factors = parser.parse(synthetic_epa_file)
    
    assert len(factors) >= 4
    
    # Table 1: Anthracite
    f1 = next(f for f in factors if "Anthracite" in f.name)
    assert f1.factor_unit == "kg CO2 / kWh"
    assert f1.physical_dimension == "energy"
    assert f1.provenance.source_dataset == "US_EPA"
    
    # Table 2: Diesel Fuel
    f2 = next(f for f in factors if "Diesel Fuel" in f.name)
    assert f2.physical_dimension == "volume"
    assert f2.original_unit == "kg CO2 / gallon"
    assert f2.factor_unit == "kg CO2 / L"
    
    # Table 6: CAMX
    f6 = next(f for f in factors if "CAMX" in f.record_id)
    assert f6.physical_dimension == "energy"
    assert f6.factor_unit == "kg CO2 / kWh"
    assert f6.original_unit == "lb CO2 / MWh"
    
    # Table 9: Aluminum Cans (Landfill & Recycle)
    f9 = next(f for f in factors if "Aluminum Cans" in f.name and "Landfill" in f.name)
    assert f9.factor_unit == "kg CO2e / kg"
    assert f9.physical_dimension == "mass"

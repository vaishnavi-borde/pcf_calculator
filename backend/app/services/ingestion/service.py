import os
import json
from typing import Dict, Any, List, Optional
from app.services.ingestion.parsers import (
    DEFRAParser,
    ADEMEParser,
    EPAParser,
    CEAParser
)
from app.services.ingestion.validator import DataQualityValidator
from app.services.ingestion.models import NormalizedEmissionFactor, StagingDatasetSummary

class StagingIngestionService:
    def __init__(self, datasets_dir: str, staging_dir: str):
        self.datasets_dir = datasets_dir
        self.staging_dir = staging_dir
        self.validator = DataQualityValidator()
        os.makedirs(staging_dir, exist_ok=True)
        
    def run_staging(self, max_rows_per_dataset: Optional[int] = None) -> Dict[str, Any]:
        """
        Parses local datasets in read-only mode, runs quality validation,
        and saves normalized records and diagnostics to local staging directory.
        DOES NOT write to production database.
        """
        parsers_config = [
            ("UK_DEFRA", "ghg-conversion-factors-2026-flat-format-revised.xlsx", DEFRAParser()),
            ("US_EPA", "ghg-emission-factors-hub-2025.xlsx", EPAParser()),
            ("INDIA_CEA", "Baseline_Carbon_Dioxide_Emission_Database_Version_22.0.xlsx", CEAParser()),
            ("ADEME_BASE_CARBONE", "Base_Carbone_V23.6.csv", ADEMEParser())
        ]
        
        overall_summary = {
            "execution_status": "COMPLETED",
            "datasets": {},
            "totals": {
                "total_parsed": 0,
                "total_validated": 0,
                "total_review_required": 0,
                "total_rejected": 0
            }
        }
        
        all_staged_records: List[NormalizedEmissionFactor] = []
        
        for name, filename, parser in parsers_config:
            filepath = os.path.join(self.datasets_dir, filename)
            if not os.path.exists(filepath):
                overall_summary["datasets"][name] = {
                    "status": "FILE_NOT_FOUND",
                    "filename": filename
                }
                continue
                
            # Parse records
            raw_records = parser.parse(filepath, max_rows=max_rows_per_dataset)
            
            # Run data quality validation
            validated_records, qual_summary = self.validator.validate_batch(raw_records)
            all_staged_records.extend(validated_records)
            
            # Collect unique categories
            categories = list({r.category for r in validated_records})[:10]
            
            # Save dataset-specific JSON (100% of records for complete reconciliation)
            dataset_out_file = os.path.join(self.staging_dir, f"{filename}.json")
            with open(dataset_out_file, 'w', encoding='utf-8') as f:
                json.dump([r.model_dump() for r in validated_records], f, indent=2, ensure_ascii=False)
                
            # Also save sample file for quick manual preview
            sample_out_file = os.path.join(self.staging_dir, f"{filename}.sample.json")
            with open(sample_out_file, 'w', encoding='utf-8') as f:
                json.dump([r.model_dump() for r in validated_records[:50]], f, indent=2, ensure_ascii=False)
                
            dataset_summary = StagingDatasetSummary(
                source_name=name,
                source_file=filename,
                total_parsed=len(raw_records),
                validated_count=qual_summary["counts"]["VALIDATED"],
                review_required_count=qual_summary["counts"]["REVIEW_REQUIRED"],
                rejected_count=qual_summary["counts"]["REJECTED"],
                categories=categories,
                sample_records=[r.model_dump() for r in validated_records[:3]],
                known_limitations=[
                    f"Sample parsed: {len(raw_records)} records" if max_rows_per_dataset else f"Full dataset: {len(raw_records)} records",
                    f"Issues flagged: {sum(qual_summary['issues'].values())} warning notes"
                ],
                issues_breakdown=qual_summary["issues"]
            )
            
            overall_summary["datasets"][name] = dataset_summary.model_dump()
            overall_summary["totals"]["total_parsed"] += len(raw_records)
            overall_summary["totals"]["total_validated"] += qual_summary["counts"]["VALIDATED"]
            overall_summary["totals"]["total_review_required"] += qual_summary["counts"]["REVIEW_REQUIRED"]
            overall_summary["totals"]["total_rejected"] += qual_summary["counts"]["REJECTED"]
            
        # Write staging summary report
        summary_path = os.path.join(self.staging_dir, "staging_summary.json")
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(overall_summary, f, indent=2)
            
        return overall_summary

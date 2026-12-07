import os
from typing import List, Optional, Any
from app.services.ingestion.models import NormalizedEmissionFactor, ProvenanceMetadata

class BaseParser:
    source_name: str = "UNKNOWN"
    
    def parse(self, filepath: str, max_rows: Optional[int] = None) -> List[NormalizedEmissionFactor]:
        raise NotImplementedError
        
    def _create_provenance(
        self,
        filepath: str,
        sheet_or_table: Optional[str] = None,
        row_num: Optional[int] = None,
        original_id: Optional[str] = None,
        publisher: Optional[str] = None,
        pub_version: Optional[str] = None
    ) -> ProvenanceMetadata:
        return ProvenanceMetadata(
            source_dataset=self.source_name,
            source_filename=os.path.basename(filepath),
            sheet_or_table=sheet_or_table,
            row_number=row_num,
            original_id=str(original_id) if original_id is not None else None,
            publisher=publisher,
            publication_version=pub_version
        )
        
    @staticmethod
    def _safe_float(val: Any) -> Optional[float]:
        if val is None:
            return None
        if isinstance(val, (int, float)):
            import math
            return None if math.isnan(val) else float(val)
        try:
            s = str(val).strip().replace(",", ".")
            # Remove any trailing footnote markers
            if s.endswith("*"):
                s = s[:-1]
            return float(s)
        except (ValueError, TypeError):
            return None

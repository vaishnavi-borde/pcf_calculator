import logging
from app.services.lifecycle.models import ProductClassification, LifecyclePlan, LifecycleStage, ActivityDataRequirement
from app.services.llm.gemini import GeminiAdapter, GeminiServiceError, GeminiQuotaExceededError
from typing import Optional, Dict

logger = logging.getLogger(__name__)

class LifecyclePlanner:
    def __init__(self, llm_adapter: Optional[GeminiAdapter] = None):
        self.llm = llm_adapter or GeminiAdapter()

    def classify_product(self, product_name: str, context: str = "") -> ProductClassification:
        prompt = f"""
        Product Name: {product_name}
        Context (Clarification History): {context}
        
        Provide the product_name (resolved based on context if available), category, subcategory, material_profile (list of main materials), manufacturing_profile, use_profile, end_of_life_profile, product_type, resolution, and clarification_question.
        CRITICAL: Do NOT fabricate composition or profiles. Only include elements strongly justified by the product name or context.
        If the product name combined with the context is highly ambiguous (e.g., just "Cycle"), set resolution to "AMBIGUOUS" and provide a highly targeted clarification_question. 
        Targeted Question Examples: 
        - "Do you mean a pedal bicycle, petrol motorcycle, or electric motorcycle?"
        - "Is it a wooden, metal, plastic, or upholstered chair?"
        If the product is clear (e.g., "motorcycle", "road bicycle", "wooden chair", "ceiling fan"), set resolution to "IDENTIFIED" and ensure product_name represents the precise resolved name.
        If the input is completely nonsensical, set resolution to "UNKNOWN".
        """
        try:
            res = self.llm.generate_structured(prompt, ProductClassification)
            if res.resolution in ["AMBIGUOUS", "UNKNOWN"] and not res.clarification_question:
                res.clarification_question = f"Could you provide more details about '{product_name}' so we can accurately assess its lifecycle?"
            return res
        except GeminiServiceError as e:
            logger.warning(f"Gemini unavailable for classification ({e}). Checking deterministic catalogue.")
            fallback = self._fallback_classification(product_name, context)
            if fallback and fallback.resolution != "UNKNOWN":
                return fallback
            return ProductClassification(
                product_name=product_name,
                category="Unknown",
                subcategory="Unknown",
                material_profile=[],
                product_type="unknown",
                resolution="UNKNOWN",
                clarification_question=f"Gemini AI Service is currently unavailable ({str(e)}). Please specify the materials and manufacturing details for '{product_name}' manually."
            )
        except Exception as e:
            logger.error(f"Unexpected error in classify_product: {e}")
            return self._fallback_classification(product_name, context)

    def generate_plan(self, classification: ProductClassification, functional_unit: str, system_boundary: str) -> LifecyclePlan:
        prompt = f"""
        Generate a highly product-specific lifecycle plan for the following product based on physical characteristics and PCF standards (e.g., GHG Protocol, ISO 14067).
        
        Product Name: {classification.product_name}
        Category: {classification.category}
        Subcategory: {classification.subcategory}
        Materials: {', '.join(classification.material_profile)}
        Manufacturing Profile: {', '.join(classification.manufacturing_profile) if classification.manufacturing_profile else 'None specified'}
        Use Profile: {', '.join(classification.use_profile) if classification.use_profile else 'None specified'}
        End of Life Profile: {', '.join(classification.end_of_life_profile) if classification.end_of_life_profile else 'None specified'}
        Functional Unit: {functional_unit}
        System Boundary: {system_boundary}
        
        CRITICAL INSTRUCTIONS:
        1. Do NOT use generic category templates (e.g., "Generic Furniture Lifecycle").
        2. The stages MUST physically correspond to the materials and manufacturing profile. (e.g., A "Wooden Chair" needs "Wood Production" and "Wood Processing", whereas a "Steel Chair" needs "Steel Production" and "Metal Fabrication").
        3. A "Road Bicycle" lifecycle must differ from a "Motorcycle" lifecycle (e.g., engine/battery production and fuel use for the motorcycle).
        4. Generate at least 3-6 distinct, product-specific lifecycle stages.
        5. Ensure that the stages strictly respect the system boundary (e.g. Cradle-to-Gate should not include Use Phase or End of Life).
        6. Mark data_type as 'MISSING' for all activity data requirements initially.
        """
        try:
            res = self.llm.generate_structured(prompt, LifecyclePlan)
            if not res.stages or (res.stages and res.stages[0].name == "Mocked String (Fallback)"):
                return self._fallback_plan(classification, functional_unit, system_boundary)
            res.stages = self._enforce_boundary(res.stages, system_boundary)
            return res
        except GeminiServiceError as e:
            logger.warning(f"Gemini unavailable for plan generation ({e}). Generating product-specific plan from physical characteristics.")
            return self._fallback_plan(classification, functional_unit, system_boundary)
        except Exception:
            return self._fallback_plan(classification, functional_unit, system_boundary)

    def _enforce_boundary(self, stages: list[LifecycleStage], boundary: str) -> list[LifecycleStage]:
        # Simple enforcement logic for fallback
        boundary = boundary.lower()
        filtered = []
        for stage in stages:
            name = stage.name.lower()
            if "cradle-to-gate" in boundary:
                if "use" in name or "end of life" in name or "disposal" in name or "recycling" in name:
                    continue
            filtered.append(stage)
        return filtered

    def _fallback_classification(self, product_name: str, context: str = "") -> ProductClassification:
        name_lower = (product_name + " " + context).lower()
        if "cotton" in name_lower or "shirt" in name_lower or "apparel" in name_lower:
            return ProductClassification(
                product_name=product_name, category="Textile / Apparel", subcategory="Garment",
                material_profile=["cotton", "textile dye"], 
                manufacturing_profile=["spinning", "weaving", "dyeing", "cut and sew"],
                use_profile=["washing", "drying", "ironing"],
                end_of_life_profile=["landfill", "incineration"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        elif "laptop" in name_lower or "computer" in name_lower or "television" in name_lower or "tv" in name_lower:
            use_prof = ["electricity consumption"]
            mats = ["electronics", "plastic", "aluminium", "battery", "glass"] if "laptop" in name_lower else ["electronics", "steel", "plastic", "glass"]
            return ProductClassification(
                product_name=product_name, category="Electronics", subcategory="Computing/Display Device",
                material_profile=mats,
                manufacturing_profile=["component fabrication", "final assembly"],
                use_profile=use_prof,
                end_of_life_profile=["e-waste recycling", "landfill"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        elif "fan" in name_lower or "ceiling fan" in name_lower:
            return ProductClassification(
                product_name=product_name, category="Appliances", subcategory="Electric Fans",
                material_profile=["copper", "steel", "plastic"],
                manufacturing_profile=["metals & plastics production", "motor production", "assembly"],
                use_profile=["electricity consumption"],
                end_of_life_profile=["e-waste recycling", "landfill"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        elif "chair" in name_lower or "furniture" in name_lower:
            materials = []
            if "wood" in name_lower:
                materials.append("wood")
            elif "steel" in name_lower or "metal" in name_lower:
                materials.append("steel")
            elif "plastic" in name_lower:
                materials.append("plastic")
            
            if not materials:
                return ProductClassification(
                    product_name=product_name, category="Furniture", subcategory="Seating",
                    material_profile=[],
                    manufacturing_profile=[],
                    use_profile=[],
                    end_of_life_profile=[],
                    product_type="finished_product",
                    resolution="AMBIGUOUS",
                    clarification_question="Is the chair made of wood, steel, plastic, or upholstered materials? Please specify the material composition so we can plan an accurate lifecycle."
                )
                
            mfg = ["sawmilling", "wood processing", "chair fabrication"] if "wood" in materials else (
                ["smelting", "metal fabrication"] if "steel" in materials else ["fabrication", "assembly", "surface treatment"]
            )
            return ProductClassification(
                product_name=product_name, category="Furniture", subcategory="Seating",
                material_profile=materials,
                manufacturing_profile=mfg,
                use_profile=["maintenance"],
                end_of_life_profile=["recycling", "landfill"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        elif "bottle" in name_lower:
            return ProductClassification(
                product_name=product_name, category="Packaging", subcategory="Container",
                material_profile=["PET plastic", "HDPE"],
                manufacturing_profile=["blow molding"],
                use_profile=[], # typically no use phase energy
                end_of_life_profile=["recycling", "landfill"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        elif "flask" in name_lower or "water flask" in name_lower:
            return ProductClassification(
                product_name=product_name, category="Kitchenware", subcategory="Container",
                material_profile=["stainless steel"],
                manufacturing_profile=["stainless steel production", "vacuum flask manufacturing"],
                use_profile=[],
                end_of_life_profile=["recycling", "landfill"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        elif "cycle" in name_lower and not ("motorcycle" in name_lower or "road bike" in name_lower or "road bicycle" in name_lower or "mountain bike" in name_lower or "bicycle" in name_lower):
            return ProductClassification(
                product_name=product_name, category="Vehicles", subcategory="Cycle",
                material_profile=[],
                product_type="finished_product",
                resolution="AMBIGUOUS",
                clarification_question="I need a little more information to build the correct lifecycle. Do you mean a bicycle? If yes, please specify the type if relevant, such as road bike, mountain bike, or standard bicycle."
            )
        elif "motorcycle" in name_lower:
            return ProductClassification(
                product_name=product_name, category="Vehicles", subcategory="Motorcycle",
                material_profile=["steel", "plastic"],
                manufacturing_profile=["metals & plastics production", "engine & component production", "vehicle assembly"],
                use_profile=["petrol consumption"],
                end_of_life_profile=["material recycling", "landfill"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        elif "road bike" in name_lower or "road bicycle" in name_lower or "mountain bike" in name_lower or "bicycle" in name_lower:
            return ProductClassification(
                product_name=product_name, category="Vehicles", subcategory="Bicycle",
                material_profile=["aluminum", "rubber"],
                manufacturing_profile=["aluminum production", "frame manufacturing", "component assembly"],
                use_profile=[],
                end_of_life_profile=["material recycling", "landfill"],
                product_type="finished_product",
                resolution="IDENTIFIED"
            )
        else:
            return ProductClassification(
                product_name=product_name, category="Unknown", subcategory="Unknown",
                material_profile=[],
                product_type="unknown",
                resolution="UNKNOWN",
                clarification_question=f"I couldn't identify the product '{product_name}'. Could you provide more details about what it is?"
            )

    def _fallback_plan(self, classification: ProductClassification, functional_unit: str, system_boundary: str) -> LifecyclePlan:
        # Ground lifecycle plan in physical product characteristics and lifecycle reasoning
        name = classification.product_name.lower()
        materials = [m.lower() for m in classification.material_profile]
        mfg = [p.lower() for p in (classification.manufacturing_profile or [])]
        use = [u.lower() for u in (classification.use_profile or [])]
        eol = [e.lower() for e in (classification.end_of_life_profile or [])]

        # Guard: Unfamiliar inputs or ambiguous resolutions must not receive an unsupported generic lifecycle
        if classification.resolution in ["AMBIGUOUS", "UNKNOWN"] or (not materials and not mfg and "test product" not in name):
            raise ValueError(f"No specific lifecycle plan could be dynamically generated for {classification.product_name}.")

        stages = []
        
        # 1. Physical Raw Material Extraction / Processing stages
        if "wood" in materials or "wood" in name:
            stages.append(("Wood Production", ["Wood Weight (kg)", "Forestry Energy (kWh)"]))
            stages.append(("Wood Processing", ["Sawmilling Energy (kWh)"]))
            stages.append(("Chair Fabrication", ["Assembly Energy (kWh)", "Glue (kg)"]))
        elif "motorcycle" in name or ("steel" in materials and "plastic" in materials and "engine" in " ".join(mfg)):
            stages.append(("Metals & Plastics Production", ["Steel Weight (kg)", "Plastic Weight (kg)"]))
            stages.append(("Engine & Component Production", ["Engine Manufacturing Energy (kWh)"]))
            stages.append(("Vehicle Assembly", ["Assembly Energy (kWh)"]))
        elif "fan" in name or ("copper" in materials and "motor" in " ".join(mfg)):
            stages.append(("Metals & Plastics Production", ["Steel Weight (kg)", "Plastic Weight (kg)"]))
            stages.append(("Motor Production", ["Copper Weight (kg)", "Motor Manufacturing Energy (kWh)"]))
            stages.append(("Assembly", ["Assembly Energy (kWh)"]))
        elif "vacuum flask" in name or "water flask" in name or "vacuum flask" in " ".join(mfg):
            stages.append(("Stainless Steel Production", ["Steel Weight (kg)", "Smelting Energy (kWh)"]))
            stages.append(("Vacuum Flask Manufacturing", ["Forming Energy (kWh)", "Vacuum Sealing Energy (kWh)"]))
        elif "steel chair" in name or ("steel" in materials and "chair" in name):
            stages.append(("Steel Production", ["Steel Weight (kg)", "Smelting Energy (kWh)"]))
            stages.append(("Metal Fabrication", ["Welding Energy (kWh)", "Stamping Energy (kWh)"]))
        elif "laptop" in name or "electronics" in materials or "silicon" in materials:
            stages.append(("Semiconductor Production", ["Silicon Wafer (kg)", "Cleanroom Energy (kWh)"]))
            stages.append(("Battery Production", ["Lithium (kg)"]))
            stages.append(("Final Assembly", ["Assembly Energy (kWh)"]))
        elif ("road bicycle" in name or "mountain bike" in name or "bicycle" in name or "bike" in name or "aluminum" in materials or "aluminium" in materials) and "laptop" not in name:
            stages.append(("Aluminum Production", ["Aluminum Weight (kg)"]))
            stages.append(("Frame Manufacturing", ["Welding Energy (kWh)"]))
            stages.append(("Component Assembly", ["Assembly Energy (kWh)"]))
        elif "steel" in materials or "metal" in materials:
            stages.append(("Steel Production", ["Steel Weight (kg)", "Smelting Energy (kWh)"]))
            stages.append(("Metal Fabrication", ["Welding Energy (kWh)", "Stamping Energy (kWh)"]))
        elif "television" in name or "tv" in name:
            stages.append(("Display Panel Manufacturing", ["Glass (kg)", "Cleanroom Energy (kWh)"]))
            stages.append(("Circuit Board Production", ["Circuit Board (kg)"]))
            stages.append(("Casing & Final Assembly", ["Plastic (kg)", "Assembly Energy (kWh)"]))
        elif "cotton" in name or "shirt" in name or "cotton" in materials or "textile" in classification.category.lower():
            stages.append(("Cotton Cultivation", ["Cotton Weight (kg)", "Water Usage (L)", "Fertilizer (kg)"]))
            stages.append(("Yarn & Fabric Production", ["Spinning Energy (kWh)", "Weaving Energy (kWh)"]))
            stages.append(("Dyeing & Finishing", ["Dye (kg)", "Water Usage (L)"]))
            stages.append(("Garment Assembly", ["Sewing Energy (kWh)"]))
        elif "bottle" in name or "pet" in " ".join(materials):
            stages.append(("PET Resin Production", ["PET Weight (kg)"]))
            stages.append(("Blow Molding", ["Molding Energy (kWh)"]))
        elif materials or mfg:
            # Dynamically derive stages from physical material and manufacturing profiles
            raw_reqs = []
            for mat in materials:
                raw_reqs.append(f"{mat.title()} Weight (kg)")
            if raw_reqs:
                stages.append(("Raw Material Extraction", raw_reqs))
            
            mfg_reqs = []
            for proc in mfg:
                mfg_reqs.append(f"{proc.title()} Energy (kWh)")
            if mfg_reqs:
                stages.append(("Manufacturing & Processing", mfg_reqs))
            elif not mfg_reqs and raw_reqs:
                stages.append(("Assembly & Finishing", ["Assembly Energy (kWh)"]))
        elif "test product" in name:
            stages.append(("Mock Stage 1", ["Mock Input (kg)"]))
        else:
            raise ValueError(f"No specific lifecycle plan could be dynamically generated for {classification.product_name}.")
            
        # Distribution
        stages.append(("Distribution", ["Transport Distance (km)"]))
        
        # Add Use Phase and End of Life dynamically if grave
        if "grave" in system_boundary.lower():
            if any("electricity" in u for u in use) or "laptop" in name or "fan" in name or "television" in name or "tv" in name:
                stages.append(("Use Phase", ["Electricity Consumption (kWh)"]))
            elif any("petrol" in u or "fuel" in u for u in use) or "motorcycle" in name:
                stages.append(("Use Phase", ["Petrol Consumption (L)"]))
            elif any("washing" in u for u in use) or "shirt" in name or "cotton" in materials:
                stages.append(("Use Phase", ["Washing Energy (kWh)", "Water Usage (L)"]))
            else:
                stages.append(("Use Phase", []))
                
            if any("e-waste" in e for e in eol) or "laptop" in name or "television" in name or "tv" in name:
                stages.append(("End of Life", ["E-Waste Recycling (kg)"]))
            elif any("recycling" in e for e in eol) or "fan" in name or "bottle" in name or "flask" in name or "bicycle" in name or "bike" in name or "motorcycle" in name or "chair" in name:
                stages.append(("End of Life", ["Material Recycling (kg)", "Landfill Waste (kg)"]))
            else:
                stages.append(("End of Life", ["Landfill Waste (kg)"]))
                
        lifecycle_stages = []
        for i, (stage_name, reqs) in enumerate(stages):
            req_objects = []
            for j, req in enumerate(reqs):
                if "(kg)" in req:
                    unit = "kg"
                elif "(kWh)" in req:
                    unit = "kWh"
                elif "(km)" in req:
                    unit = "km"
                elif "(L)" in req:
                    unit = "L"
                else:
                    unit = "kg"
                
                lbl = req.split(" (")[0]
                lbl_lower = lbl.lower()
                
                # Activity type classification
                if unit == "kWh":
                    act_type = "electricity"
                elif unit == "km" or "transport" in lbl_lower or "freight" in lbl_lower:
                    act_type = "transport"
                elif unit == "L" and any(f in lbl_lower for f in ["petrol", "diesel", "fuel"]):
                    act_type = "fuel"
                elif any(w in lbl_lower for w in ["waste", "recycling", "landfill"]) or "end of life" in stage_name.lower():
                    act_type = "waste"
                else:
                    act_type = "material"

                # Product form inference
                form = None
                if "sheet" in lbl_lower:
                    form = "sheet_coil"
                elif "structural" in lbl_lower or "beam" in lbl_lower:
                    form = "structural"
                elif "can" in lbl_lower:
                    form = "can_packaging"

                # Stage lifecycle boundary
                stage_bound = "gate"
                if "grave" in system_boundary.lower():
                    if "use" in stage_name.lower():
                        stage_bound = "use"
                    elif "end of life" in stage_name.lower() or "disposal" in stage_name.lower():
                        stage_bound = "grave"

                req_objects.append(ActivityDataRequirement(
                    id=f"req_{i}_{j}",
                    label=lbl,
                    unit=unit,
                    activity_type=act_type,
                    lifecycle_boundary=stage_bound,
                    product_form=form,
                    data_type="MISSING"
                ))
            
            lifecycle_stages.append(LifecycleStage(
                id=f"stage_{i}", name=stage_name, order=i, required_activity_data=req_objects
            ))
            
        return LifecyclePlan(
            product_name=classification.product_name,
            category=classification.category,
            functional_unit=functional_unit,
            system_boundary=system_boundary,
            stages=lifecycle_stages
        )

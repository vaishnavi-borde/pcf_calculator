from sqlalchemy.orm import Session, selectinload, joinedload
from sqlalchemy.exc import ProgrammingError, OperationalError, IntegrityError
from app.db.models import (
    Conversation, Message, CalculationSession, User,
    FunctionalUnit, SystemBoundary, LifecycleStage, ProcessActivity,
    EmissionResult, DataRequirement, DataRecord, ProxyAssumption, EmissionFactor,
    ValidationResult
)
import uuid
import json
import logging

logger = logging.getLogger(__name__)

class DatabaseConfigurationError(Exception):
    pass

def is_table_missing_error(e: Exception) -> bool:
    err_str = str(e).lower()
    return "does not exist" in err_str or "undefinedtable" in err_str

def ensure_user(db: Session, user_id: str, email: str = None):
    try:
        # 1. Check by user_id
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            return user

        # 2. Create new user with fallback for unique email constraint
        effective_email = email or f"{user_id}@placeholder.com"
        existing_email_check = db.query(User).filter(User.email == effective_email).first()
        if existing_email_check and existing_email_check.id != user_id:
            effective_email = f"{user_id}_{uuid.uuid4().hex[:6]}@placeholder.com"

        new_user = User(id=user_id, email=effective_email, role="user")
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user
    except Exception as e:
        db.rollback()
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                return user
        except Exception:
            db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        return None

def get_conversation(db: Session, conversation_id: str):
    try:
        return (
            db.query(Conversation)
            .options(selectinload(Conversation.messages), joinedload(Conversation.session))
            .filter(Conversation.id == conversation_id)
            .first()
        )
    except Exception as e:
        db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        raise

def create_conversation(db: Session, user_id: str, email: str = None, title: str = "New Calculation"):
    try:
        user = ensure_user(db, user_id, email)
        effective_uid = user.id if user else user_id
        conv = Conversation(id=str(uuid.uuid4()), user_id=effective_uid, title=title)
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return conv
    except Exception as e:
        db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        raise

def update_conversation_title(db: Session, conversation_id: str, title: str):
    try:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conv and conv.title != title:
            conv.title = title
            db.commit()
    except Exception:
        db.rollback()
        pass

def save_message(db: Session, conversation_id: str, role: str, content: str):
    try:
        msg = Message(id=str(uuid.uuid4()), conversation_id=conversation_id, role=role, content=content)
        db.add(msg)
        
        from sqlalchemy import func
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conv:
            conv.updated_at = func.now()
            
        db.commit()
        db.refresh(msg)
        return msg
    except Exception as e:
        db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        raise

def sync_session_relational_models(db: Session, session_id: str, state_dict: dict):
    """
    Synchronizes in-memory PCFState with the relational database schema
    (FunctionalUnit, SystemBoundary, LifecycleStage, ProcessActivity, EmissionResult, DataRecord, ProxyAssumption).
    Preserves audit trails and avoids duplicate records.
    """
    if not session_id or not isinstance(state_dict, dict):
        return

    try:
        # 1. FunctionalUnit
        fu_str = state_dict.get("functional_unit")
        if fu_str:
            fu = db.query(FunctionalUnit).filter(FunctionalUnit.session_id == session_id).first()
            if not fu:
                fu = FunctionalUnit(session_id=session_id, unit=fu_str, quantity=1.0)
                db.add(fu)
            else:
                fu.unit = fu_str

        # 2. SystemBoundary
        sb_str = state_dict.get("system_boundary")
        if sb_str:
            sb = db.query(SystemBoundary).filter(SystemBoundary.session_id == session_id).first()
            if not sb:
                sb = SystemBoundary(session_id=session_id, scope=sb_str)
                db.add(sb)
            else:
                sb.scope = sb_str

        # 3. Lifecycle Stages
        stages_plan = (state_dict.get("lifecycle_plan") or {}).get("stages", [])
        stage_map = {}
        existing_stages = db.query(LifecycleStage).filter(LifecycleStage.session_id == session_id).all()
        existing_by_name = {s.name: s for s in existing_stages}

        for idx, s_data in enumerate(stages_plan):
            s_name = s_data.get("name")
            if not s_name:
                continue
            if s_name in existing_by_name:
                stage_obj = existing_by_name[s_name]
                stage_obj.order_index = idx
            else:
                stage_obj = LifecycleStage(session_id=session_id, name=s_name, order_index=idx)
                db.add(stage_obj)
                db.flush()
            stage_map[s_name] = stage_obj

        # 4. Process Activities, Data Records & Proxy Assumptions (batched to avoid N+1 DB round-trips)
        primary_data = state_dict.get("primary_data") or []
        if not primary_data:
            db.commit()
            return

        all_factors = (state_dict.get("secondary_factors") or []) + (state_dict.get("emission_factors") or [])
        factors_by_id = {f.get("id"): f for f in all_factors if isinstance(f, dict) and f.get("id")}
        summary_map = {s.get("activity_name"): s for s in (state_dict.get("activity_summary") or [])}

        stage_ids = list({s.id for s in stage_map.values() if s and s.id} | {s.id for s in existing_stages if s and s.id})
        act_by_key = {}
        if stage_ids:
            for existing_act in db.query(ProcessActivity).filter(ProcessActivity.stage_id.in_(stage_ids)).all():
                act_by_key[(existing_act.stage_id, existing_act.name)] = existing_act

        prepared_activities = []
        added_activities = False

        for act_data in primary_data:
            act_name = act_data.get("name")
            if not act_name:
                continue
            stage_name = act_data.get("lifecycle_stage") or act_data.get("stage_name") or "Production"
            stage_obj = stage_map.get(stage_name) or (existing_stages[0] if existing_stages else None)
            stage_id = stage_obj.id if stage_obj else None

            act_obj = act_by_key.get((stage_id, act_name)) if stage_id else None
            ef_info = factors_by_id.get(act_data.get("ef_id"))
            sum_info = summary_map.get(act_name) or {}

            is_proxy = (
                (ef_info and (ef_info.get("is_proxy") or "PROXY" in str(ef_info.get("source_classification", ""))))
                or sum_info.get("is_proxy")
                or "Proxy" in str(sum_info.get("factor_source", ""))
                or act_data.get("data_type") == "PROXY"
            )

            proxy_val = ef_info.get("value") if (ef_info and is_proxy) else (sum_info.get("factor_value") if is_proxy else None)
            proxy_unit = ef_info.get("unit") if (ef_info and is_proxy) else (sum_info.get("factor_unit") if is_proxy else None)

            if not act_obj:
                act_obj = ProcessActivity(
                    stage_id=stage_id,
                    name=act_name,
                    data_type="Proxy" if is_proxy else act_data.get("data_type", "Primary"),
                    quantity=act_data.get("quantity"),
                    unit=act_data.get("unit"),
                    provenance_notes=act_data.get("provenance") or sum_info.get("reason"),
                    proxy_factor_value=proxy_val,
                    proxy_factor_unit=proxy_unit
                )
                db.add(act_obj)
                if stage_id:
                    act_by_key[(stage_id, act_name)] = act_obj
                added_activities = True
            else:
                act_obj.quantity = act_data.get("quantity")
                act_obj.unit = act_data.get("unit")
                act_obj.data_type = "Proxy" if is_proxy else act_data.get("data_type", "Primary")
                act_obj.proxy_factor_value = proxy_val
                act_obj.proxy_factor_unit = proxy_unit
                act_obj.provenance_notes = act_data.get("provenance") or sum_info.get("reason")

            prepared_activities.append((act_data, act_name, act_obj, ef_info, sum_info, is_proxy))

        if added_activities:
            db.flush()

        act_ids = [item[2].id for item in prepared_activities if item[2].id is not None]
        dreq_by_act = {}
        eres_by_act = {}
        if act_ids:
            for dr in db.query(DataRequirement).filter(DataRequirement.activity_id.in_(act_ids)).all():
                dreq_by_act[dr.activity_id] = dr
            for er in db.query(EmissionResult).filter(EmissionResult.activity_id.in_(act_ids)).all():
                eres_by_act[er.activity_id] = er

        prepared_reqs = []
        added_reqs = False

        for act_data, act_name, act_obj, ef_info, sum_info, is_proxy in prepared_activities:
            d_req = dreq_by_act.get(act_obj.id)
            if not d_req:
                d_req = DataRequirement(
                    activity_id=act_obj.id,
                    parameter_name=act_name,
                    canonical_unit=act_data.get("unit") or "kg",
                    acquisition_status="ACQUIRED" if act_data.get("quantity") is not None else "AWAITING_PRIMARY_DATA"
                )
                db.add(d_req)
                dreq_by_act[act_obj.id] = d_req
                added_reqs = True
            else:
                d_req.acquisition_status = "ACQUIRED" if act_data.get("quantity") is not None else "AWAITING_PRIMARY_DATA"

            f_val = ef_info.get("value") if ef_info else sum_info.get("factor_value")
            f_unit = ef_info.get("unit") if ef_info else sum_info.get("factor_unit")
            f_source = ef_info.get("source_type") if ef_info else sum_info.get("factor_source")
            f_provenance = ef_info.get("provenance") if ef_info else sum_info.get("reason")

            if state_dict.get("total_co2e") is not None and f_val is not None and act_data.get("quantity") is not None:
                try:
                    q = float(act_data["quantity"])
                    val = float(f_val)
                    calculated_co2e = q * val
                    e_res = eres_by_act.get(act_obj.id)
                    if not e_res:
                        e_res = EmissionResult(activity_id=act_obj.id, calculated_co2e=calculated_co2e)
                        db.add(e_res)
                        eres_by_act[act_obj.id] = e_res
                    else:
                        e_res.calculated_co2e = calculated_co2e
                except Exception:
                    pass

            if f_val is not None:
                prepared_reqs.append((act_data, d_req, ef_info, sum_info, is_proxy, f_val, f_unit, f_source, f_provenance))

        if added_reqs:
            db.flush()

        req_ids = [item[1].id for item in prepared_reqs if item[1].id is not None]
        drec_by_req = {}
        if req_ids:
            for rec in db.query(DataRecord).filter(DataRecord.requirement_id.in_(req_ids)).all():
                drec_by_req[rec.requirement_id] = rec

        prepared_recs = []
        added_recs = False

        for act_data, d_req, ef_info, sum_info, is_proxy, f_val, f_unit, f_source, f_provenance in prepared_reqs:
            d_rec = drec_by_req.get(d_req.id)
            classification = "PROXY" if is_proxy else ("PRIMARY" if "PRIMARY" in str(f_source or "") else "SECONDARY")

            if not d_rec:
                d_rec = DataRecord(
                    requirement_id=d_req.id,
                    source_classification=classification,
                    value=f_val,
                    original_unit=f_unit,
                    normalized_value=f_val,
                    normalized_unit=f_unit,
                    source=f_source,
                    validation_status="VALIDATED",
                    provenance=f_provenance,
                    is_approved=True
                )
                db.add(d_rec)
                drec_by_req[d_req.id] = d_rec
                added_recs = True
            else:
                d_rec.source_classification = classification
                d_rec.value = f_val
                d_rec.normalized_value = f_val
                d_rec.source = f_source
                d_rec.provenance = f_provenance

            if is_proxy:
                prepared_recs.append((act_data, d_rec, ef_info, sum_info, f_source))

        if added_recs:
            db.flush()

        rec_ids = [item[1].id for item in prepared_recs if item[1].id is not None]
        pa_by_rec = {}
        if rec_ids:
            for pa in db.query(ProxyAssumption).filter(ProxyAssumption.record_id.in_(rec_ids)).all():
                pa_by_rec[pa.record_id] = pa

        for act_data, d_rec, ef_info, sum_info, f_source in prepared_recs:
            proxy_assump = (ef_info.get("proxy_assumption") if ef_info else None) or act_data.get("proxy_assumption")
            if not proxy_assump:
                proxy_assump = {
                    "estimation_method": sum_info.get("estimation_method") or f_source or "Domain-Aware Proxy",
                    "rationale": sum_info.get("reason") or "Domain-aware proxy factor assignment",
                    "uncertainty_confidence": sum_info.get("uncertainty_confidence") or "MEDIUM",
                    "source_evidence": f_source or "Staged Benchmark",
                    "model_metadata": json.dumps(sum_info.get("assumptions", [])) if sum_info.get("assumptions") else None
                }

            if proxy_assump and isinstance(proxy_assump, dict):
                pa_obj = pa_by_rec.get(d_rec.id)
                if not pa_obj:
                    pa_obj = ProxyAssumption(
                        record_id=d_rec.id,
                        estimation_method=proxy_assump.get("estimation_method") or "Proxy Estimation",
                        rationale=proxy_assump.get("rationale") or "Proxy Assumption",
                        uncertainty_confidence=proxy_assump.get("uncertainty_confidence") or "MEDIUM",
                        source_evidence=proxy_assump.get("source_evidence"),
                        model_metadata=proxy_assump.get("model_metadata") or (json.dumps(proxy_assump.get("assumptions")) if proxy_assump.get("assumptions") else None),
                        approval_status=True
                    )
                    db.add(pa_obj)
                    pa_by_rec[d_rec.id] = pa_obj
                else:
                    pa_obj.estimation_method = proxy_assump.get("estimation_method") or pa_obj.estimation_method
                    pa_obj.rationale = proxy_assump.get("rationale") or pa_obj.rationale
                    pa_obj.uncertainty_confidence = proxy_assump.get("uncertainty_confidence") or pa_obj.uncertainty_confidence
                    pa_obj.source_evidence = proxy_assump.get("source_evidence") or pa_obj.source_evidence

        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning(f"Failed to sync relational models for session {session_id}: {e}")

def save_calculation_session(db: Session, session_id: str, conversation_id: str, state_json: str, status: str, product_name: str = None):
    try:
        calc_session = db.query(CalculationSession).filter(CalculationSession.id == session_id).first()
        if not calc_session:
            calc_session = CalculationSession(
                id=session_id, 
                conversation_id=conversation_id,
                status=status,
                current_state_json=state_json,
                product_name=product_name
            )
            db.add(calc_session)
        else:
            calc_session.current_state_json = state_json
            calc_session.status = status
            calc_session.product_name = product_name
            if not calc_session.conversation_id:
                calc_session.conversation_id = conversation_id
        db.commit()
        db.refresh(calc_session)

        # Sync relational models in background of save
        try:
            state_data = json.loads(state_json) if isinstance(state_json, str) else state_json
            sync_session_relational_models(db, session_id, state_data)
        except Exception as e:
            logger.warning(f"Relational sync skipped: {e}")

        return calc_session
    except Exception as e:
        db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        raise

def get_calculation_session_by_conv(db: Session, conversation_id: str):
    try:
        return db.query(CalculationSession).filter(
            (CalculationSession.conversation_id == conversation_id) |
            (CalculationSession.id == conversation_id)
        ).first()
    except Exception as e:
        db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        raise

def get_user_conversations(db: Session, user_id: str):
    try:
        return db.query(Conversation).filter(Conversation.user_id == user_id).order_by(Conversation.updated_at.desc()).all()
    except Exception as e:
        db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        raise

def delete_conversation(db: Session, conversation_id: str, user_id: str) -> str:
    """
    Deletes a conversation owned by user_id along with its messages, session,
    and child relational records. Returns 'deleted', 'not_found', or 'forbidden'.
    """
    try:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not conv:
            return "not_found"
        if conv.user_id != user_id:
            return "forbidden"

        sessions = db.query(CalculationSession).filter(
            CalculationSession.conversation_id == conversation_id
        ).all()
        for sess in sessions:
            db.query(ValidationResult).filter(
                ValidationResult.session_id == sess.id
            ).delete(synchronize_session=False)

        db.delete(conv)
        db.commit()
        return "deleted"
    except Exception as e:
        db.rollback()
        if is_table_missing_error(e):
            raise DatabaseConfigurationError("Conversation tables are unavailable in the current database.")
        raise

"""CertGen JSON API.

Single Flask function that serves the React frontend. Deployed on Vercel as
``/api/*``; the React app is built by Vite and served from the same project.
"""
import io
import os
import sys
import uuid
import zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from flask import Flask, jsonify, request, send_file
from sqlalchemy import func

from models import (
    Base, Certificate, CertificateBatch, Participant, StoredFile, Template,
    TemplateGroup,
)
from utils.certificate_generator import generate_certificate
from utils.db import get_session, init_connection
from utils.excel_parser import parse_file

app = Flask(__name__)
app.url_map.strict_slashes = False
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024

engine = init_connection()
Base.metadata.create_all(engine)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _iso(dt):
    return dt.isoformat() if dt else None


def _read_stored_file(stored_id):
    session = get_session()
    try:
        sf = session.get(StoredFile, stored_id)
        return (sf.data, sf.filename, sf.mime) if sf else (None, None, None)
    finally:
        session.close()


def _file_bytes(file_path):
    """Return (bytes, filename, mime) for a db:// or filesystem path."""
    if not file_path:
        return None, None, None
    if file_path.startswith("db://"):
        return _read_stored_file(int(file_path[5:]))
    full = os.path.join(os.getcwd(), file_path)
    if not os.path.exists(full):
        return None, None, None
    with open(full, "rb") as f:
        return f.read(), os.path.basename(full), None


def _store_bytes(data, filename, mime, session):
    sf = StoredFile(filename=filename, mime=mime, data=data)
    session.add(sf)
    session.flush()
    return sf


def _detect_position_from_filename(filename):
    import re
    name = os.path.splitext(filename)[0].lower().replace("-", " ").replace("_", " ")
    if re.search(r"\b1st\b|first", name):
        return "1st"
    if re.search(r"\b2nd\b|second", name):
        return "2nd"
    if re.search(r"\b3rd\b|third", name):
        return "3rd"
    return "Participation"


def _template_payload(t):
    return {
        "id": t.id,
        "name": t.name,
        "position": t.position_label,
        "file_type": t.file_type,
        "placeholders": t.get_placeholders(),
        "preview_url": f"/api/templates/{t.id}/preview",
    }


def _group_payload(g, templates):
    return {
        "id": g.id,
        "name": g.name,
        "description": g.description or "",
        "created_at": _iso(g.created_at),
        "templates": [_template_payload(t) for t in templates],
    }


def _batch_payload(b):
    return {
        "id": b.id,
        "name": b.name,
        "template_group_id": b.template_group_id,
        "event_type": b.event_type or "non_isa",
        "status": b.status,
        "total_count": b.total_count or 0,
        "generated_count": b.generated_count or 0,
        "sent_count": b.sent_count or 0,
        "failed_count": b.failed_count or 0,
        "error_message": b.error_message or "",
        "created_at": _iso(b.created_at),
        "completed_at": _iso(b.completed_at),
    }


def _participant_payload(p):
    return {
        "id": p.id,
        "name": p.name,
        "email": p.email,
        "prize_position": p.prize_position,
        "extra_data": p.get_extra_data(),
        "batch_id": p.batch_id,
    }


def _certificate_payload(c):
    data, _, _ = _file_bytes(c.file_path)
    return {
        "id": c.id,
        "batch_id": c.batch_id,
        "participant_id": c.participant_id,
        "participant_name": c.participant.name if c.participant else "Unknown",
        "participant_email": c.participant.email if c.participant else "",
        "status": c.status,
        "error_message": c.error_message or "",
        "sent_at": _iso(c.sent_at),
        "created_at": _iso(c.created_at),
        "has_file": data is not None,
        "download_url": f"/api/certificates/{c.id}/download" if data is not None else None,
    }


@app.errorhandler(Exception)
def _unhandled(err):
    from werkzeug.exceptions import HTTPException
    if isinstance(err, HTTPException):
        return jsonify({"error": err.description}), err.code
    app.logger.exception("Unhandled API error")
    return jsonify({"error": str(err)}), 500


# --------------------------------------------------------------------------
# Meta
# --------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return jsonify({"ok": True, "app": "CertGen API"})


@app.get("/api/stats")
def stats():
    session = get_session()
    try:
        template_count = session.query(TemplateGroup).filter_by(is_deleted=False).count()
        participant_count = session.query(Participant).count()
        batch_count = session.query(CertificateBatch).count()
        certificate_count = session.query(Certificate).count()
        status_counts = dict(
            session.query(Certificate.status, func.count(Certificate.id))
            .group_by(Certificate.status).all()
        )
        recent = (
            session.query(CertificateBatch)
            .order_by(CertificateBatch.created_at.desc())
            .limit(5).all()
        )
        return jsonify({
            "templates": template_count,
            "participants": participant_count,
            "batches": batch_count,
            "certificates": certificate_count,
            "status_counts": status_counts,
            "recent_batches": [_batch_payload(b) for b in recent],
        })
    finally:
        session.close()


# --------------------------------------------------------------------------
# Templates
# --------------------------------------------------------------------------

@app.get("/api/template-groups")
def list_template_groups():
    session = get_session()
    try:
        groups = (
            session.query(TemplateGroup).filter_by(is_deleted=False)
            .order_by(TemplateGroup.created_at.desc()).all()
        )
        payload = []
        for g in groups:
            templates = (
                session.query(Template)
                .filter_by(group_id=g.id, is_deleted=False)
                .order_by(Template.id).all()
            )
            payload.append(_group_payload(g, templates))
        return jsonify(payload)
    finally:
        session.close()


@app.post("/api/template-groups")
def upload_template_group():
    name = (request.form.get("name") or "").strip()
    description = (request.form.get("description") or "").strip()
    fields_raw = request.form.get("placeholders") or "participant_name, prize_position, event_name, date"
    fields = [f.strip() for f in fields_raw.split(",") if f.strip()]
    files = request.files.getlist("files")

    if not files:
        return jsonify({"error": "Select at least one template file."}), 400

    group_name = name or f"Template Group {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}"
    session = get_session()
    try:
        group = TemplateGroup(name=group_name, description=description)
        session.add(group)
        session.flush()

        added = []
        for file in files:
            if not file or not file.filename:
                continue
            ext = os.path.splitext(file.filename)[1].lower()
            if ext not in (".png", ".jpg", ".jpeg", ".pdf"):
                continue
            data = file.read()
            mime = file.mimetype or ("application/pdf" if ext == ".pdf" else f"image/{ext[1:]}")
            sf = _store_bytes(data, file.filename, mime, session)
            position = _detect_position_from_filename(file.filename)
            template = Template(
                name=f"{group_name} - {position}",
                description=description,
                file_path=f"db://{sf.id}",
                file_type=ext[1:],
                position_label=position,
                group_id=group.id,
            )
            template.set_placeholders(fields)
            session.add(template)
            added.append(position)

        if not added:
            session.rollback()
            return jsonify({"error": "No supported files (PNG, JPG, PDF)."}), 400

        session.commit()
        templates = session.query(Template).filter_by(group_id=group.id, is_deleted=False).all()
        return jsonify(_group_payload(group, templates)), 201
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@app.delete("/api/template-groups/<int:group_id>")
def delete_template_group(group_id):
    session = get_session()
    try:
        group = session.get(TemplateGroup, group_id)
        if not group:
            return jsonify({"error": "Template group not found."}), 404
        group.is_deleted = True
        for t in session.query(Template).filter_by(group_id=group_id).all():
            t.is_deleted = True
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


@app.get("/api/templates/<int:template_id>/preview")
def preview_template(template_id):
    session = get_session()
    try:
        t = session.get(Template, template_id)
        if not t:
            return jsonify({"error": "Template not found."}), 404
        file_path, file_type = t.file_path, t.file_type
    finally:
        session.close()
    data, filename, mime = _file_bytes(file_path)
    if data is None:
        return jsonify({"error": "Template file missing."}), 404
    mime = mime or ("application/pdf" if file_type == "pdf" else f"image/{file_type}")
    return send_file(io.BytesIO(data), mimetype=mime, download_name=filename or f"template.{file_type}")


# --------------------------------------------------------------------------
# Batches
# --------------------------------------------------------------------------

@app.get("/api/batches")
def list_batches():
    session = get_session()
    try:
        batches = session.query(CertificateBatch).order_by(CertificateBatch.created_at.desc()).all()
        return jsonify([_batch_payload(b) for b in batches])
    finally:
        session.close()


@app.post("/api/batches")
def create_batch():
    uploaded = request.files.get("file")
    if not uploaded:
        return jsonify({"error": "Select a CSV or Excel file."}), 400

    name = (request.form.get("name") or "").strip()
    event_type = request.form.get("event_type") or "non_isa"
    group_raw = request.form.get("template_group_id") or ""
    template_group_id = int(group_raw) if group_raw.isdigit() else None

    ext = os.path.splitext(uploaded.filename)[1].lower() or ".xlsx"
    tmp_dir = "/tmp" if os.path.isdir("/tmp") else os.getcwd()
    temp_path = os.path.join(tmp_dir, f"{uuid.uuid4().hex}{ext}")
    uploaded.save(temp_path)

    try:
        parse_result = parse_file(temp_path)
    finally:
        try:
            os.remove(temp_path)
        except OSError:
            pass

    if parse_result.valid_count == 0:
        return jsonify({
            "error": "No valid participants found.",
            "details": parse_result.errors[:10],
        }), 400

    batch_name = name or f"Batch {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}"
    session = get_session()
    try:
        batch = CertificateBatch(
            name=batch_name,
            template_group_id=template_group_id,
            event_type=event_type,
            status="pending",
            total_count=0,
        )
        session.add(batch)
        session.flush()
        for parsed in parse_result.participants:
            if not parsed.is_valid():
                continue
            participant = Participant(
                name=parsed.name,
                email=parsed.email,
                prize_position=parsed.prize_position,
                batch_id=batch.id,
            )
            participant.set_extra_data(parsed.extra_data)
            session.add(participant)
            batch.total_count += 1
        session.commit()
        return jsonify({
            "batch": _batch_payload(batch),
            "warnings": parse_result.errors[:10],
        }), 201
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _batch_detail(session, batch_id):
    batch = session.get(CertificateBatch, batch_id)
    if not batch:
        return None
    participants = (
        session.query(Participant).filter_by(batch_id=batch_id)
        .order_by(Participant.id).all()
    )
    certificates = (
        session.query(Certificate).filter_by(batch_id=batch_id)
        .order_by(Certificate.id).all()
    )
    return {
        "batch": _batch_payload(batch),
        "template_group_name": batch.template_group.name if batch.template_group else None,
        "participants": [_participant_payload(p) for p in participants],
        "certificates": [_certificate_payload(c) for c in certificates],
    }


@app.get("/api/batches/<int:batch_id>")
def get_batch(batch_id):
    session = get_session()
    try:
        detail = _batch_detail(session, batch_id)
        if not detail:
            return jsonify({"error": "Batch not found."}), 404
        return jsonify(detail)
    finally:
        session.close()


@app.delete("/api/batches/<int:batch_id>")
def delete_batch(batch_id):
    session = get_session()
    try:
        batch = session.get(CertificateBatch, batch_id)
        if not batch:
            return jsonify({"error": "Batch not found."}), 404
        stored_ids = []
        for c in session.query(Certificate).filter_by(batch_id=batch_id).all():
            if c.file_path and c.file_path.startswith("db://"):
                stored_ids.append(int(c.file_path[5:]))
        session.delete(batch)
        session.flush()
        if stored_ids:
            session.query(StoredFile).filter(StoredFile.id.in_(stored_ids)).delete(synchronize_session=False)
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


def _resolve_template_source(session, template, batch):
    """Return (path_on_disk, template_type, temp_paths) for a participant template."""
    tmp_dir = "/tmp" if os.path.isdir("/tmp") else os.getcwd()
    built_in_dir = os.path.join(
        os.getcwd(), "uploads", "templates",
        "isa_events" if (batch.event_type or "non_isa") == "isa" else "non_isa_events",
    )
    position = (template.position_label or "").strip().lower()
    pos_to_file = {
        "1st": "1.png", "first": "1.png",
        "2nd": "2.png", "second": "2.png",
        "volunteer": "volunteer.png",
        "winner": "winner.png",
    }
    candidate = os.path.join(built_in_dir, pos_to_file.get(position, "1.png"))
    if os.path.exists(candidate):
        return candidate, "png", []

    data, filename, _ = _file_bytes(template.file_path)
    if data is None:
        raise FileNotFoundError(f"Template file missing for {template.name}")
    temp = os.path.join(tmp_dir, f"tpl_{uuid.uuid4().hex}.{template.file_type}")
    with open(temp, "wb") as f:
        f.write(data)
    return temp, template.file_type, [temp]


@app.post("/api/batches/<int:batch_id>/generate")
def generate_batch(batch_id):
    session = get_session()
    generated = failed = 0
    try:
        batch = session.get(CertificateBatch, batch_id)
        if not batch:
            return jsonify({"error": "Batch not found."}), 404
        if not batch.template_group_id:
            return jsonify({"error": "No template group assigned to this batch."}), 400
        group = session.get(TemplateGroup, batch.template_group_id)
        if not group or group.is_deleted:
            return jsonify({"error": "Template group not found or deleted."}), 400

        participants = (
            session.query(Participant).filter_by(batch_id=batch_id)
            .order_by(Participant.id).all()
        )
        if not participants:
            return jsonify({"error": "Batch has no participants."}), 400

        batch.status = "generating"
        session.commit()

        tmp_dir = "/tmp" if os.path.isdir("/tmp") else os.getcwd()
        for participant in participants:
            existing = (
                session.query(Certificate)
                .filter_by(batch_id=batch_id, participant_id=participant.id).first()
            )
            temp_paths = []
            out_path = os.path.join(tmp_dir, f"cert_{uuid.uuid4().hex}.pdf")
            try:
                template = group.get_template_for_position(participant.prize_position)
                if not template:
                    raise ValueError(f"No template for position: {participant.prize_position}")

                template_path, template_type, temp_paths = _resolve_template_source(
                    session, template, batch
                )

                extra = participant.get_extra_data()
                event_name = (
                    extra.get("Event") or extra.get("event") or extra.get("Event Name")
                    or extra.get("event_name") or batch.name
                )
                date_val = (
                    extra.get("Date") or extra.get("date") or extra.get("Event Date")
                    or extra.get("event_date") or ""
                )
                data = {
                    "participant_name": participant.name,
                    "email": participant.email,
                    "prize_position": participant.prize_position,
                    "event_name": event_name,
                    "Event": event_name,
                    "date": date_val,
                    "Date": date_val,
                }
                data.update(extra)

                if existing is None:
                    existing = Certificate(
                        batch_id=batch.id,
                        participant_id=participant.id,
                        template_id=template.id,
                        status="generating",
                    )
                    session.add(existing)
                    session.flush()
                else:
                    existing.template_id = template.id
                    existing.status = "generating"
                    existing.error_message = ""
                    session.flush()

                generate_certificate(
                    template_path=template_path,
                    template_type=template_type,
                    output_path=out_path,
                    data=data,
                    placeholders=None,
                )

                with open(out_path, "rb") as f:
                    pdf_bytes = f.read()
                sf = _store_bytes(pdf_bytes, f"certificate_{existing.id}.pdf", "application/pdf", session)
                existing.file_path = f"db://{sf.id}"
                existing.status = "generated"
                generated += 1
            except Exception as exc:
                failed += 1
                if existing is not None:
                    existing.status = "failed"
                    existing.error_message = str(exc)
            finally:
                for path in temp_paths + [out_path]:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
                session.commit()

        batch = session.get(CertificateBatch, batch_id)
        batch.generated_count = generated
        batch.failed_count = failed
        batch.status = "generated" if failed == 0 else ("completed" if generated > 0 else "failed")
        batch.error_message = f"{generated} generated, {failed} failed" if failed else ""
        session.commit()
        return jsonify({"generated": generated, "failed": failed, "batch": _batch_payload(batch)})
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()



@app.get("/api/certificates/<int:cert_id>/download")
def download_certificate(cert_id):
    session = get_session()
    try:
        cert = session.get(Certificate, cert_id)
        if not cert:
            return jsonify({"error": "Certificate not found."}), 404
        file_path = cert.file_path
        name = cert.participant.name if cert.participant else f"cert_{cert_id}"
    finally:
        session.close()
    data, filename, _ = _file_bytes(file_path)
    if data is None:
        return jsonify({"error": "Certificate file not found."}), 404
    return send_file(io.BytesIO(data), mimetype="application/pdf",
                     as_attachment=True, download_name=f"{name.replace(' ', '_')}.pdf")


@app.get("/api/batches/<int:batch_id>/zip")
def download_zip(batch_id):
    session = get_session()
    try:
        batch = session.get(CertificateBatch, batch_id)
        if not batch:
            return jsonify({"error": "Batch not found."}), 404
        certs = session.query(Certificate).filter_by(batch_id=batch_id).order_by(Certificate.id).all()
        entries = []
        for c in certs:
            if c.status not in ("generated", "sent"):
                continue
            data, _, _ = _file_bytes(c.file_path)
            if data is None:
                continue
            name = c.participant.name.replace("/", "_") if c.participant else f"cert_{c.id}"
            entries.append((f"{name}.pdf", data))
        batch_name = batch.name
    finally:
        session.close()
    if not entries:
        return jsonify({"error": "No generated certificates to download."}), 404
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries:
            zf.writestr(name, data)
    buf.seek(0)
    safe = batch_name.replace(" ", "_").replace("/", "_")[:50]
    return send_file(buf, mimetype="application/zip", as_attachment=True,
                     download_name=f"{safe}_certificates.zip")


# --------------------------------------------------------------------------
# Verification
# --------------------------------------------------------------------------

@app.get("/api/verify/<int:cert_id>")
def verify(cert_id):
    session = get_session()
    try:
        cert = session.get(Certificate, cert_id)
        if not cert:
            return jsonify({"error": "Certificate not found."}), 404
        participant = cert.participant
        batch = cert.batch
        if not participant or not batch:
            return jsonify({"error": "Certificate data is incomplete."}), 404
        return jsonify({
            "certificate": {
                "id": cert.id,
                "status": cert.status,
                "valid": cert.status in ("generated", "sent"),
                "issued": _iso(cert.created_at),
                "sent": _iso(cert.sent_at),
                "template": cert.template.name if cert.template else None,
            },
            "recipient": {
                "name": participant.name,
                "email": participant.email,
                "achievement": participant.prize_position,
                "extra_data": participant.get_extra_data(),
            },
            "batch": {"id": batch.id, "name": batch.name, "status": batch.status},
            "download_url": f"/api/certificates/{cert.id}/download",
        })
    finally:
        session.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=True)

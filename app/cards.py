from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.http_utils import as_str, get_payload, parse_bool, parse_optional_int, wants_json
from app.services.flashcard_service import (
    DEFAULT_BORDER_RADIUS,
    DEFAULT_CARD_COLOR,
    MAX_BORDER_RADIUS,
    MAX_CONTENT_LENGTH,
    MAX_TITLE_LENGTH,
    MIN_BORDER_RADIUS,
    PRESET_CARD_COLORS,
    FlashcardError,
    create_flashcard,
    delete_flashcard,
    get_user_flashcard,
    normalize_border_radius,
    normalize_hex_color,
    serialize_flashcard,
    update_flashcard,
)
from app.services.folder_service import ensure_default_folder, list_user_folders

cards_bp = Blueprint("cards", __name__, url_prefix="/cards")


def _parse_border_flag(payload: dict) -> bool:
    # Em formulários HTML, checkbox desmarcada não é enviada no POST (ausência = False).
    if request.is_json:
        return parse_bool(payload.get("has_border"), default=True)
    return "has_border" in payload


def _parse_optional_folder_id(raw_value) -> int | None:
    try:
        return parse_optional_int(raw_value)
    except (TypeError, ValueError) as exc:
        raise FlashcardError("Pasta inválida.", status_code=400, field="folder_id") from exc


def _extract_card_form(payload: dict) -> dict:
    return {
        "title": as_str(payload.get("title", "")),
        "front": as_str(payload.get("front", "")),
        "back": as_str(payload.get("back", "")),
        "front_color": payload.get("front_color") if payload.get("front_color") is not None else DEFAULT_CARD_COLOR,
        "back_color": payload.get("back_color") if payload.get("back_color") is not None else DEFAULT_CARD_COLOR,
        "has_border": _parse_border_flag(payload),
        "border_radius": payload.get("border_radius", DEFAULT_BORDER_RADIUS),
        "folder_id": payload.get("folder_id", ""),
    }


def _editor_context(mode: str, action_url: str, user_id: int) -> dict:
    folders = list_user_folders(user_id)
    return {
        "mode": mode,
        "action_url": action_url,
        "folders": folders,
        "preset_colors": PRESET_CARD_COLORS,
        "min_radius": MIN_BORDER_RADIUS,
        "max_radius": MAX_BORDER_RADIUS,
        "max_title_length": MAX_TITLE_LENGTH,
        "max_content_length": MAX_CONTENT_LENGTH,
    }


def _sanitize_editor_form(form_data: dict) -> dict:
    """Garante cores e raio válidos antes de re-renderizar atributos style='' no template."""
    safe = dict(form_data)
    for field in ("front_color", "back_color"):
        try:
            safe[field] = normalize_hex_color(safe.get(field), field=field)
        except FlashcardError:
            safe[field] = DEFAULT_CARD_COLOR
    try:
        safe["border_radius"] = normalize_border_radius(safe.get("border_radius"))
    except FlashcardError:
        safe["border_radius"] = DEFAULT_BORDER_RADIUS
    return safe


def _render_editor_error(err: FlashcardError, form_data: dict, ctx: dict):
    if wants_json():
        return jsonify({"error": err.message, "field": err.field}), err.status_code
    return (
        render_template(
            "cards/create.html",
            error=err.message,
            error_field=err.field,
            form_data=_sanitize_editor_form(form_data),
            **ctx,
        ),
        err.status_code,
    )


@cards_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    default_folder = ensure_default_folder(current_user.id)
    ctx = _editor_context(mode="create", action_url=url_for("cards.create"), user_id=current_user.id)

    if request.method == "GET":
        requested_folder = request.args.get("folder", type=int)
        valid_ids = {f["id"] for f in ctx["folders"]}
        initial_folder_id = requested_folder if requested_folder in valid_ids else default_folder.id
        default_form = {
            "title": "",
            "front": "",
            "back": "",
            "front_color": DEFAULT_CARD_COLOR,
            "back_color": DEFAULT_CARD_COLOR,
            "has_border": True,
            "border_radius": DEFAULT_BORDER_RADIUS,
            "folder_id": initial_folder_id,
        }
        return render_template("cards/create.html", form_data=default_form, **ctx)

    form_data = _extract_card_form(get_payload())

    try:
        folder_id = _parse_optional_folder_id(form_data["folder_id"])
        card = create_flashcard(
            user_id=current_user.id,
            title=form_data["title"],
            front=form_data["front"],
            back=form_data["back"],
            front_color=form_data["front_color"],
            back_color=form_data["back_color"],
            has_border=form_data["has_border"],
            border_radius=form_data["border_radius"],
            folder_id=folder_id,
        )
    except FlashcardError as err:
        return _render_editor_error(err, form_data, ctx)

    if wants_json():
        return jsonify({"flashcard": serialize_flashcard(card)}), 201

    flash("Flashcard criado com sucesso.", "success")
    if card.folder_id and card.folder_id != default_folder.id:
        return redirect(url_for("main.index", folder=card.folder_id))
    return redirect(url_for("main.index"))


@cards_bp.route("/<int:card_id>/edit", methods=["GET", "POST"])
@login_required
def edit(card_id: int):
    try:
        card = get_user_flashcard(current_user.id, card_id)
    except FlashcardError as err:
        if wants_json():
            return jsonify({"error": err.message}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("main.index"))

    default_folder = ensure_default_folder(current_user.id)
    ctx = _editor_context(
        mode="edit",
        action_url=url_for("cards.edit", card_id=card.id),
        user_id=current_user.id,
    )

    if request.method == "GET":
        form_data = {
            "title": card.title,
            "front": card.front,
            "back": card.back,
            "front_color": card.front_color,
            "back_color": card.back_color,
            "has_border": card.has_border,
            "border_radius": card.border_radius,
            "folder_id": card.folder_id or default_folder.id,
        }
        return render_template("cards/create.html", form_data=form_data, **ctx)

    form_data = _extract_card_form(get_payload())

    try:
        folder_id = _parse_optional_folder_id(form_data["folder_id"])
        updated = update_flashcard(
            user_id=current_user.id,
            card_id=card.id,
            title=form_data["title"],
            front=form_data["front"],
            back=form_data["back"],
            front_color=form_data["front_color"],
            back_color=form_data["back_color"],
            has_border=form_data["has_border"],
            border_radius=form_data["border_radius"],
            folder_id=folder_id,
        )
    except FlashcardError as err:
        return _render_editor_error(err, form_data, ctx)

    if wants_json():
        return jsonify({"flashcard": serialize_flashcard(updated)}), 200

    flash("Flashcard atualizado com sucesso.", "success")
    if updated.folder_id and updated.folder_id != default_folder.id:
        return redirect(url_for("main.index", folder=updated.folder_id))
    return redirect(url_for("main.index"))


@cards_bp.post("/<int:card_id>/delete")
@login_required
def delete(card_id: int):
    # Exclusão via POST com CSRF e checagem de dono para impedir remoção por terceiros.
    try:
        delete_flashcard(current_user.id, card_id)
    except FlashcardError as err:
        if wants_json():
            return jsonify({"error": err.message}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("main.index"))

    if wants_json():
        return jsonify({"status": "ok"}), 200

    flash("Flashcard excluído com sucesso.", "info")
    return redirect(url_for("main.index"))

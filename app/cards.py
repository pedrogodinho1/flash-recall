from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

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
    serialize_flashcard,
)

cards_bp = Blueprint("cards", __name__, url_prefix="/cards")


def _wants_json() -> bool:
    return (
        request.is_json
        or request.accept_mimetypes.best == "application/json"
    )


def _get_payload() -> dict:
    if request.is_json:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}
    return request.form.to_dict()


def _parse_border_flag(payload: dict) -> bool:
    # Em formulários HTML, checkbox desmarcada não é enviada no POST (ausência = False).
    if request.is_json:
        return bool(payload.get("has_border", True))
    return "has_border" in payload


@cards_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    default_form = {
        "title": "",
        "front": "",
        "back": "",
        "front_color": DEFAULT_CARD_COLOR,
        "back_color": DEFAULT_CARD_COLOR,
        "has_border": True,
        "border_radius": DEFAULT_BORDER_RADIUS,
    }

    template_ctx = {
        "preset_colors": PRESET_CARD_COLORS,
        "min_radius": MIN_BORDER_RADIUS,
        "max_radius": MAX_BORDER_RADIUS,
        "max_title_length": MAX_TITLE_LENGTH,
        "max_content_length": MAX_CONTENT_LENGTH,
    }

    if request.method == "GET":
        return render_template("cards/create.html", form_data=default_form, **template_ctx)

    payload = _get_payload()
    form_data = {
        "title": payload.get("title", ""),
        "front": payload.get("front", ""),
        "back": payload.get("back", ""),
        "front_color": payload.get("front_color") or DEFAULT_CARD_COLOR,
        "back_color": payload.get("back_color") or DEFAULT_CARD_COLOR,
        "has_border": _parse_border_flag(payload),
        "border_radius": payload.get("border_radius", DEFAULT_BORDER_RADIUS),
    }

    try:
        card = create_flashcard(
            user_id=current_user.id,
            title=form_data["title"],
            front=form_data["front"],
            back=form_data["back"],
            front_color=form_data["front_color"],
            back_color=form_data["back_color"],
            has_border=form_data["has_border"],
            border_radius=form_data["border_radius"],
        )
    except FlashcardError as err:
        if _wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "cards/create.html",
                error=err.message,
                error_field=err.field,
                form_data=form_data,
                **template_ctx,
            ),
            err.status_code,
        )

    if _wants_json():
        return jsonify({"flashcard": serialize_flashcard(card)}), 201

    flash("Flashcard criado com sucesso.", "success")
    return redirect(url_for("main.index"))

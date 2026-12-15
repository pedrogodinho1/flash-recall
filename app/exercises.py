from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.http_utils import as_str, get_payload, wants_json
from app.services.exercise_service import (
    MAX_EXERCISE_ANSWER_LENGTH,
    MAX_EXERCISE_NAME_LENGTH,
    MIN_EXERCISE_CARDS,
    ExerciseError,
    create_exercise,
    delete_exercise,
    get_exercise_card_ids,
    get_exercise_playable_cards,
    has_user_exercise,
    list_selectable_flashcards,
    list_user_exercises,
    serialize_exercise,
    update_exercise,
)
from app.services.folder_service import list_user_folders

exercises_bp = Blueprint("exercises", __name__, url_prefix="/exercises")


def _extract_selected_ids_for_form(raw_ids) -> set[int]:
    """Converte IDs recebidos para destacar checkboxes já marcados em caso de erro no formulário."""
    selected: set[int] = set()
    if not isinstance(raw_ids, list):
        return selected
    for item in raw_ids:
        try:
            parsed = int(item)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            selected.add(parsed)
    return selected


def _extract_exercise_input() -> tuple[str, object]:
    """Lê nome e lista de card_ids a partir de JSON ou formulário HTML (preservando múltiplos checkboxes)."""
    if request.is_json:
        payload = get_payload()
        return as_str(payload.get("name", "")), payload.get("card_ids")
    return as_str(request.form.get("name", "")), request.form.getlist("card_ids")


def _editor_context(mode: str, action_url: str, user_id: int) -> dict:
    return {
        "mode": mode,
        "action_url": action_url,
        "cards": list_selectable_flashcards(user_id),
        "folders": list_user_folders(user_id),
        "min_cards": MIN_EXERCISE_CARDS,
        "max_name_length": MAX_EXERCISE_NAME_LENGTH,
    }


@exercises_bp.get("/")
@login_required
def index():
    exercises = list_user_exercises(current_user.id)
    if wants_json():
        return jsonify(
            {
                "exercises": [
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "card_count": item["card_count"],
                        "created_at": item["created_at"].isoformat() if item["created_at"] else None,
                    }
                    for item in exercises
                ]
            }
        ), 200

    # Se o usuário ainda não criou nenhum exercício, leva direto para a página de criação.
    if not exercises:
        return redirect(url_for("exercises.create"))

    return render_template(
        "exercises/index.html",
        exercises=exercises,
        min_cards=MIN_EXERCISE_CARDS,
    )


@exercises_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    ctx = _editor_context(mode="create", action_url=url_for("exercises.create"), user_id=current_user.id)

    if request.method == "GET":
        return render_template(
            "exercises/create.html",
            form_data={"name": ""},
            selected_ids=set(),
            **ctx,
        )

    raw_name, raw_card_ids = _extract_exercise_input()

    try:
        exercise = create_exercise(
            user_id=current_user.id,
            raw_card_ids=raw_card_ids,
            name=raw_name,
        )
    except ExerciseError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "exercises/create.html",
                error=err.message,
                error_field=err.field,
                form_data={"name": raw_name},
                selected_ids=_extract_selected_ids_for_form(raw_card_ids if isinstance(raw_card_ids, list) else []),
                **ctx,
            ),
            err.status_code,
        )

    play_url = url_for("exercises.play", exercise_id=exercise.id)
    if wants_json():
        card_count = len(set(int(cid) for cid in raw_card_ids))
        return jsonify({"exercise": serialize_exercise(exercise, card_count), "play_url": play_url}), 201

    return redirect(play_url)


@exercises_bp.route("/<int:exercise_id>/edit", methods=["GET", "POST"])
@login_required
def edit(exercise_id: int):
    try:
        exercise, existing_card_ids = get_exercise_card_ids(current_user.id, exercise_id)
    except ExerciseError as err:
        if wants_json():
            return jsonify({"error": err.message}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("exercises.index"))

    ctx = _editor_context(
        mode="edit",
        action_url=url_for("exercises.edit", exercise_id=exercise.id),
        user_id=current_user.id,
    )

    if request.method == "GET":
        return render_template(
            "exercises/create.html",
            form_data={"name": exercise.name},
            selected_ids=existing_card_ids,
            **ctx,
        )

    raw_name, raw_card_ids = _extract_exercise_input()

    try:
        updated = update_exercise(
            user_id=current_user.id,
            exercise_id=exercise.id,
            raw_card_ids=raw_card_ids,
            name=raw_name,
        )
    except ExerciseError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "exercises/create.html",
                error=err.message,
                error_field=err.field,
                form_data={"name": raw_name},
                selected_ids=_extract_selected_ids_for_form(raw_card_ids if isinstance(raw_card_ids, list) else []),
                **ctx,
            ),
            err.status_code,
        )

    if wants_json():
        card_count = len(set(int(cid) for cid in raw_card_ids))
        return jsonify({"exercise": serialize_exercise(updated, card_count)}), 200

    flash("Exercício atualizado com sucesso.", "success")
    return redirect(url_for("exercises.index"))


@exercises_bp.post("/<int:exercise_id>/delete")
@login_required
def delete(exercise_id: int):
    # Exclusão via POST com CSRF e verificação de dono para impedir remoção por terceiros.
    try:
        delete_exercise(current_user.id, exercise_id)
    except ExerciseError as err:
        if wants_json():
            return jsonify({"error": err.message}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("exercises.index"))

    if wants_json():
        return jsonify({"status": "ok"}), 200

    flash("Exercício excluído com sucesso.", "info")
    if has_user_exercise(current_user.id):
        return redirect(url_for("exercises.index"))
    return redirect(url_for("main.index"))


@exercises_bp.get("/<int:exercise_id>/play")
@login_required
def play(exercise_id: int):
    try:
        exercise, cards = get_exercise_playable_cards(current_user.id, exercise_id)
    except ExerciseError as err:
        if wants_json():
            return jsonify({"error": err.message}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("exercises.index"))

    if not cards:
        message = "Este exercício não possui mais flashcards disponíveis. Crie um novo exercício."
        if wants_json():
            return jsonify({"error": message}), 400
        flash(message, "info")
        return redirect(url_for("exercises.create"))

    if wants_json():
        return jsonify(
            {
                "exercise": serialize_exercise(exercise, len(cards)),
                "cards": cards,
                "max_answer_length": MAX_EXERCISE_ANSWER_LENGTH,
            }
        ), 200

    return render_template(
        "exercises/play.html",
        exercise=exercise,
        cards=cards,
        max_answer_length=MAX_EXERCISE_ANSWER_LENGTH,
    )

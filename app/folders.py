from flask import Blueprint, flash, jsonify, redirect, url_for
from flask_login import current_user, login_required

from app.http_utils import get_payload, wants_json
from app.services.folder_service import (
    FolderError,
    create_folder,
    delete_folder,
    move_folder,
    rename_folder,
    serialize_folder,
)

folders_bp = Blueprint("folders", __name__, url_prefix="/folders")


def _parse_optional_parent_id(raw_value) -> int | None:
    if raw_value is None or raw_value == "":
        return None
    if isinstance(raw_value, bool):
        raise FolderError("Pasta pai inválida.", status_code=400, field="parent_id")
    try:
        return int(raw_value)
    except (TypeError, ValueError) as exc:
        raise FolderError("Pasta pai inválida.", status_code=400, field="parent_id") from exc


@folders_bp.post("/new")
@login_required
def create():
    payload = get_payload()
    try:
        parent_id = _parse_optional_parent_id(payload.get("parent_id"))
        folder = create_folder(
            user_id=current_user.id,
            name=payload.get("name", ""),
            parent_id=parent_id,
        )
    except FolderError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("main.index"))

    if wants_json():
        return jsonify({"folder": serialize_folder(folder)}), 201

    flash(f'Pasta "{folder.name}" criada com sucesso.', "success")
    return redirect(url_for("main.index", folder=folder.id))


@folders_bp.post("/<int:folder_id>/rename")
@login_required
def rename(folder_id: int):
    payload = get_payload()
    try:
        folder = rename_folder(
            user_id=current_user.id,
            folder_id=folder_id,
            new_name=payload.get("name", ""),
        )
    except FolderError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("main.index"))

    if wants_json():
        return jsonify({"folder": serialize_folder(folder)}), 200

    flash(f'Pasta renomeada para "{folder.name}".', "success")
    return redirect(url_for("main.index", folder=folder.id))


@folders_bp.post("/<int:folder_id>/move")
@login_required
def move(folder_id: int):
    payload = get_payload()
    try:
        target_parent_id = _parse_optional_parent_id(payload.get("parent_id"))
        folder = move_folder(
            user_id=current_user.id,
            folder_id=folder_id,
            target_parent_id=target_parent_id,
        )
    except FolderError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("main.index"))

    if wants_json():
        return jsonify({"folder": serialize_folder(folder)}), 200

    if folder.parent_id is None:
        flash(f'Pasta "{folder.name}" movida para a raiz.', "success")
    else:
        flash(f'Pasta "{folder.name}" movida como subpasta.', "success")
    return redirect(url_for("main.index", folder=folder.id))


@folders_bp.post("/<int:folder_id>/delete")
@login_required
def delete(folder_id: int):
    payload = get_payload()
    try:
        card_action = payload.get("card_action", "move")
        target_folder_id = _parse_optional_parent_id(payload.get("target_folder_id"))
        result = delete_folder(
            user_id=current_user.id,
            folder_id=folder_id,
            card_action=card_action,
            target_folder_id=target_folder_id,
        )
    except FolderError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        flash(err.message, "error")
        return redirect(url_for("main.index"))

    if wants_json():
        return jsonify({"status": "ok", **result}), 200

    if result["affected_cards"] == 0:
        flash("Pasta excluída com sucesso.", "info")
    elif result["card_action"] == "delete":
        flash("Pasta e seus flashcards foram excluídos.", "info")
    else:
        flash(
            f'Pasta excluída. Os flashcards foram movidos para "{result["destination_name"]}".',
            "info",
        )
    return redirect(url_for("main.index"))

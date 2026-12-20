"""Версионированный REST API поверх того же сервиса, что используют HTML-страницы."""

import logging

from flask import Blueprint, current_app, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from contacts import ContactConflictError, ContactDraftBuilder, ContactValidationError
from logic import matches


api = Blueprint("api", __name__)
logger = logging.getLogger(__name__)

OPENAPI = {
    "openapi": "3.0.3",
    "info": {"title": "SunTouch Contacts API", "version": "1.0"},
    "paths": {
        "/api/v1/contacts": {
            "get": {
                "summary": "Список контактов",
                "parameters": [{"name": "q", "in": "query", "schema": {"type": "string"}}],
                "responses": {"200": {"description": "Массив карточек контактов"}},
            },
            "post": {
                "summary": "Создать контакт",
                "requestBody": {"required": True, "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/ContactDraft"}}
                }},
                "responses": {
                    "201": {"description": "Созданная карточка"},
                    "422": {"description": "Ошибки полей"},
                },
            },
        },
        "/api/v1/contacts/{contact_id}": {
            "parameters": [{"name": "contact_id", "in": "path", "required": True,
                            "schema": {"type": "integer", "minimum": 1}}],
            "get": {"summary": "Получить контакт", "responses": {
                "200": {"description": "Карточка"}, "404": {"description": "Не найден"}}},
            "put": {
                "summary": "Обновить контакт с проверкой revision",
                "requestBody": {"required": True, "content": {
                    "application/json": {"schema": {"allOf": [
                        {"$ref": "#/components/schemas/ContactDraft"},
                        {"type": "object", "required": ["revision"], "properties": {
                            "revision": {"type": "integer", "minimum": 1}
                        }},
                    ]}}
                }},
                "responses": {"200": {"description": "Обновлённая карточка"},
                              "409": {"description": "Версия устарела"}},
            },
            "delete": {"summary": "Удалить контакт", "responses": {
                "204": {"description": "Удалено"}, "404": {"description": "Не найден"}}},
        },
    },
    "components": {"schemas": {
        "ContactDraft": {
            "type": "object",
            "required": ["name", "phone", "email", "circle"],
            "properties": {
                "name": {"type": "string", "maxLength": 80},
                "phone": {"type": "string", "maxLength": 30},
                "email": {"type": "string", "maxLength": 254},
                "role": {"type": "string", "maxLength": 90},
                "circle": {"type": "string"},
                "note": {"type": "string", "maxLength": 1500},
                "favorite": {"type": "boolean"},
            },
        },
        "Contact": {"allOf": [
            {"$ref": "#/components/schemas/ContactDraft"},
            {"type": "object", "required": ["id", "revision"], "properties": {
                "id": {"type": "integer"}, "revision": {"type": "integer"},
                "photo": {"type": "string", "nullable": True},
            }},
        ]},
        "ApiError": {"type": "object", "properties": {"error": {"type": "object"}}},
    }},
}


def service():
    return current_app.extensions["contact_service"]


def public_contact(person: dict) -> dict:
    result = dict(person)
    result["favorite"] = bool(result["favorite"])
    return result


def error_body(code, message, fields=None):
    return {"error": {"code": code, "message": message, "fields": fields or []}}


def json_object():
    if not request.is_json:
        return None, (jsonify(error_body("JSON_REQUIRED", "Передайте тело с Content-Type: application/json")), 415)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, (jsonify(error_body("INVALID_JSON", "Ожидается JSON-объект")), 400)
    return payload, None


@api.get("/api/v1/contacts")
def list_contacts():
    people = service().list()
    query = request.args.get("q", "").strip()
    if query:
        people = [person for person in people if matches(person, query)]
    return jsonify([public_contact(person) for person in people])


@api.post("/api/v1/contacts")
def create_contact():
    payload, error = json_object()
    if error:
        return error
    data = (
        ContactDraftBuilder()
        .from_mapping(payload)
        .favorite(payload.get("favorite") is True or payload.get("favorite") == 1)
        .build()
    )
    contact_id = service().save(data)
    response = jsonify(public_contact(service().get(contact_id)))
    response.status_code = 201
    response.headers["Location"] = f"/api/v1/contacts/{contact_id}"
    return response


@api.get("/api/v1/contacts/<int:contact_id>")
def get_contact(contact_id):
    person = service().get(contact_id)
    if person is None:
        return jsonify(error_body("CONTACT_NOT_FOUND", "Контакт не найден")), 404
    return jsonify(public_contact(person))


@api.put("/api/v1/contacts/<int:contact_id>")
def update_contact(contact_id):
    payload, error = json_object()
    if error:
        return error
    revision = payload.get("revision")
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
        return jsonify(error_body(
            "VALIDATION_ERROR", "Проверьте поля запроса",
            [{"field": "revision", "message": "Передайте текущую целую версию карточки."}],
        )), 422
    data = (
        ContactDraftBuilder()
        .from_mapping(payload)
        .favorite(payload.get("favorite") is True or payload.get("favorite") == 1)
        .identity(contact_id, revision)
        .build()
    )
    service().save(data)
    return jsonify(public_contact(service().get(contact_id)))


@api.delete("/api/v1/contacts/<int:contact_id>")
def delete_contact(contact_id):
    if service().delete(contact_id) is None:
        return jsonify(error_body("CONTACT_NOT_FOUND", "Контакт не найден")), 404
    return "", 204


@api.get("/api/openapi.json")
def openapi_document():
    return jsonify(OPENAPI)


@api.get("/api/docs")
def api_docs():
    return render_template("api_docs.html", active="contacts", filters={})


@api.errorhandler(ContactValidationError)
def invalid_contact(error):
    fields = [{"field": key, "message": message} for key, message in error.errors.items()]
    return jsonify(error_body("VALIDATION_ERROR", "Проверьте поля контакта", fields)), 422


@api.errorhandler(ContactConflictError)
def stale_contact(error):
    return jsonify(error_body("REVISION_CONFLICT", str(error))), 409


@api.errorhandler(HTTPException)
def http_error(error):
    return jsonify(error_body(f"HTTP_{error.code}", error.description)), error.code


@api.errorhandler(Exception)
def internal_error(error):
    logger.error("Ошибка API %s %s", request.method, request.path, exc_info=error)
    return jsonify(error_body("INTERNAL_ERROR", "Не удалось выполнить запрос")), 500

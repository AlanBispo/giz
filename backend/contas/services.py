from uuid import uuid4

from django.contrib.auth import login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpRequest

from .models import Usuario
from .selectors import buscar_usuario_por_email


def criar_conta(*, nome: str, email: str, perfil: str, senha: str) -> Usuario:
    if buscar_usuario_por_email(email=email) is not None:
        raise ValidationError({"email": "Já existe um usuário com este e-mail."})
    usuario = Usuario(
        username=uuid4().hex, first_name=nome, email=Usuario.objects.normalize_email(email), perfil=perfil,
    )
    try:
        validate_password(senha, usuario)
    except ValidationError as erro:
        raise ValidationError({"senha": erro.messages}) from erro

    usuario.set_password(senha)
    try:
        with transaction.atomic():
            usuario.save()
    except IntegrityError as erro:
        if getattr(getattr(erro.__cause__, "diag", None), "constraint_name", None) != "contas_usuario_email_unico":
            raise
        raise ValidationError({"email": "Já existe um usuário com este e-mail."}) from erro
    return usuario


def iniciar_sessao(*, request: HttpRequest, email: str, senha: str) -> Usuario | None:
    usuario = buscar_usuario_por_email(email=email)
    if usuario is None:
        Usuario().set_password(senha)
        return None

    if not usuario.check_password(senha) or not usuario.is_active:
        return None

    login(request, usuario)
    return usuario


def encerrar_sessao(*, request: HttpRequest) -> None:
    logout(request)

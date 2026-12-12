from http import HTTPStatus
from services.services_usuarios import gerar_hash_usuario
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from db.sessions import async_get_session
from models.usuarios import User
from schemas.schema_utils import Message
from schemas.schemas_usuario import (
    s_Usuario_created,
    s_Usuario_out,
    s_Usuario_update_,
    s_Usuario_Update_out,
    s_Usuarios_Response,
)
from services.services_usuarios import validar_filial_e_empresas
from services.services_auth import get_current_user
from models.enums_perfil import Perfis, GESTAO_DE_ACESSOS

router = APIRouter(prefix='/usuarios', tags=['Usuários'])


@router.post('/', status_code=HTTPStatus.CREATED, response_model=s_Usuario_out)
async def create_user(
    dados: s_Usuario_created,
    cred=Depends(get_current_user),
    session=Depends(async_get_session),
    ):

    perfil_atual = cred['perfil']
    permitidos = GESTAO_DE_ACESSOS.get(perfil_atual,[])

    if dados.perfil not in permitidos:
        raise HTTPException(
            HTTPStatus.FORBIDDEN,
            detail='Você não possui permissão'
        )


    stmt = select(User).where(User.email == dados.email)
    email_existente = await session.scalar(stmt)

    if email_existente:
        raise HTTPException(HTTPStatus.CONFLICT, detail='Email já cadastrado')


    await validar_filial_e_empresas(
        session=session,
        dados=dados,
        cred=cred,
        empresa_id_atual=dados.empresa_id,
        filial_id_atual=dados.filial_id,
    )

    model = User(
        nome=dados.nome,
        email=dados.email,
        perfil=dados.perfil,
        senha_hash=gerar_hash_usuario(dados.senha),
        empresa_id=dados.empresa_id,
        filial_id=dados.filial_id,
    )

    try:
        session.add(model)
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(HTTPStatus.CONFLICT)

    await session.refresh(model)
    return model


@router.get('/', status_code=HTTPStatus.OK, response_model=s_Usuarios_Response)
async def read_all_users(
    empresa_id: int | None = None, session=Depends(async_get_session)
):

    if empresa_id:
        stmt = select(User).where(User.empresa_id == empresa_id)
        all_users = await session.scalars(stmt)

        if not all_users.all():
            raise HTTPException(
                HTTPStatus.NOT_FOUND, detail='Não existem usuários para esta empresa'
            )
        return {'usuarios': all_users.all()}

    stmt = select(User)
    all_users = await session.scalars(stmt)

    return {'usuarios': all_users.all()}


@router.get('/{id_user}', status_code=HTTPStatus.OK, response_model=s_Usuario_out)
async def read_user(id_user: int, session=Depends(async_get_session)):

    stmt = select(User).where(User.id == id_user)
    user = await session.scalar(stmt)

    if not user:
        raise HTTPException(HTTPStatus.NOT_FOUND, detail='Usuário inexistente')
    return user


@router.patch(
    '/{id_user}', status_code=HTTPStatus.OK, response_model=s_Usuario_Update_out
)
async def update_user(
    id_user: int,
    dados: s_Usuario_update_, 
    session=Depends(async_get_session),
    cred=Depends(get_current_user),
):


    perfil_atual = cred['perfil']
    permitidos = GESTAO_DE_ACESSOS.get(perfil_atual,[])


    if 'perfil' in dados.model_fields_set:

        if dados.perfil not in permitidos:
            raise HTTPException(
                HTTPStatus.FORBIDDEN,
                detail='Você não possui permissão'
            )
    

    stmt = select(User).where(User.id == id_user)
    user = await session.scalar(stmt)

    if user:
        if user.perfil not in permitidos:
            raise HTTPException(
                HTTPStatus.FORBIDDEN,
                detail='Você não possui permissão 2'
            )

    if not user:
        raise HTTPException(HTTPStatus.NOT_FOUND, detail='Usuário inexistente')



    if dados.email is not None and dados.email != user.email:
        stmt = select(User).where(User.email == dados.email)
        email_existente = await session.scalar(stmt)

        if email_existente:
            raise HTTPException(HTTPStatus.CONFLICT, detail='Email já cadastrado')

    await validar_filial_e_empresas(session, dados, cred,empresa_id_atual=user.empresa_id, empresta_destino_id=dados.perfil)

    try:
        model = dados.model_dump(exclude_unset=True)

        if 'senha' in model:
            senha = model.pop('senha')
            model['senha_hash'] = gerar_hash_usuario(senha) #python executa o de dentro primeiro
        for k, v in model.items():
            setattr(user, k, v)
        await session.commit()
        await session.refresh(user)
        return user

    except IntegrityError:
        await session.rollback()
        raise HTTPException(HTTPStatus.CONFLICT)


@router.delete('/{id_user}', status_code=HTTPStatus.OK, response_model=Message)
async def delete_user(id_user: int, session=Depends(async_get_session)):

    stmt = select(User).where(User.id == id_user)
    user = await session.scalar(stmt)

    if not user:
        raise HTTPException(HTTPStatus.NOT_FOUND, detail='Usuário inexistente')

    try:
        await session.delete(user)
        await session.commit()
        return {'message': 'Usuário excluído'}

    except IntegrityError:
        await session.rollback()
        raise HTTPException(HTTPStatus.CONFLICT)

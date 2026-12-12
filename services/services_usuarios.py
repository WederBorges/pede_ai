# Validação rota usuarios ####
from http import HTTPStatus
from os import getenv
from pwdlib import PasswordHash
from fastapi import HTTPException
from sqlalchemy import select
from models.enums_perfil import Perfis
from models.empresas_e_filiais import Empresas, Filiais


async def validar_filial_e_empresas(
    session, dados, cred, empresa_id_atual=None, filial_id_atual=None, empresta_destino_id=None
):

    
    perfil_usu_atual = cred['perfil']

    
    empresa_id = (
        dados.empresa_id if dados.empresa_id is not None else empresa_id_atual
    )  # rota patch
    filial_id = (
        dados.filial_id if dados.filial_id is not None else filial_id_atual
    )  # rota post (create_user)

    if perfil_usu_atual != Perfis.USUARIO_CHAVE:
            if empresa_id != cred['empresa_id'] or empresta_destino_id != cred['perfil']:
                raise HTTPException(
                    HTTPStatus.FORBIDDEN,
                    detail='Você não possui permissão para esta empresa'
                )
       
    
    if empresa_id is not None:
        stmt = select(Empresas).where(Empresas.id == empresa_id)
        validacao = await session.scalar(stmt)

        if validacao is None:
            raise HTTPException(HTTPStatus.CONFLICT, detail='Empresa inexistente')

    if filial_id is not None:
        stmt = select(Filiais).where(Filiais.id == filial_id)
        validacao1 = await session.scalar(stmt)

        if validacao1 is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, detail='Filial inexistente')

        stmt2 = select(Filiais).where(
            Filiais.id == filial_id, Filiais.empresa_id == empresa_id
        )
        validacao2 = await session.scalar(stmt2)

        if validacao2 is None:
            raise HTTPException(
                HTTPStatus.NOT_FOUND, detail='Filial não pertence a empresa'
            )

    return empresa_id, filial_id


password_hash = PasswordHash.recommended()
def gerar_hash_usuario(senha_entrada: str) -> str:
    """Gerar hash senha do usuário"""
    return password_hash.hash(senha_entrada)

def verificar_senha(senha_entrada:str, senha_hash: str) -> bool:
    """Verifica se o hash bate com a senha"""
    return password_hash.verify(senha_entrada, senha_hash)

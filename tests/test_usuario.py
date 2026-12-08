from http import HTTPStatus
import json

import pytest
from sqlalchemy import select

from models.enums_perfil import Perfis
from models.usuarios import User
from schemas.schemas_usuario import s_Usuario_out
from tests.conftest import usuario_teste


@pytest.mark.asyncio
async def test_create_user(client, async_session, empresa_teste):

    dados = {
        'nome': 'teste',
        'email': 'teste',
        'senha': 'teste',
        'empresa_id': empresa_teste.id,
        'filial_id': None,
        'perfil': Perfis.USUARIO_FILIAL,
    }

    response = client.post('/usuarios', json=dados)

    assert response.status_code == HTTPStatus.CREATED
    stmt = select(User).where(User.id == response.json()['id'])
    user_bd = await async_session.scalar(stmt)
    assert user_bd.id == response.json()['id']


@pytest.mark.asyncio
async def test_all_users(client, usuario_teste):

    response = client.get('/usuarios')

    validado = s_Usuario_out.model_validate(usuario_teste).model_dump(mode='json')

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'usuarios': [validado]}


@pytest.mark.asyncio
async def test_user(client, usuario_teste, async_session):

    response = client.get(f'/usuarios/{usuario_teste.id}')

    validado = s_Usuario_out.model_validate(usuario_teste).model_dump(mode='json')

    assert response.status_code == HTTPStatus.OK
    assert response.json() == validado


@pytest.mark.asyncio
async def test_update_user_empresa(client, usuario_teste, async_session):

    dados = {'nome': 'wederteste', 'empresa_id': usuario_teste.empresa_id}

    response = client.patch(f'/usuarios/{usuario_teste.id}', json=dados)
    userbd = await async_session.scalar(
        select(User).where(User.id == response.json()['id'])
    )

    assert response.status_code == HTTPStatus.OK
    assert userbd.nome == dados['nome']


@pytest.mark.asyncio
async def test_update_user_filial(
    client, usuario_teste, async_session, filial_teste, empresa_teste
):

    await async_session.refresh(usuario_teste)
    await async_session.refresh(filial_teste)
    await async_session.refresh(empresa_teste)

    dados = {'nome': 'wederteste', 'filial_id': filial_teste.id}

    response = client.patch(f'/usuarios/{usuario_teste.id}', json=dados)

    userbd = await async_session.scalar(
        select(User).where(User.id == response.json()['id'])
    )

    assert response.status_code == HTTPStatus.OK
    assert userbd.nome == dados['nome']


@pytest.mark.asyncio
async def test_update_user_filial_inexistente(
    client, usuario_teste, async_session, filial_teste, empresa_teste
):
    await async_session.refresh(empresa_teste)
    await async_session.refresh(filial_teste)
    await async_session.refresh(usuario_teste)

    filial_id = filial_teste.id
    usuario_id = usuario_teste.id

    dados = {'nome': 'wederteste', 'filial_id': filial_id + 999}

    response = client.patch(f'/usuarios/{usuario_id}', json=dados)
    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json() == {'detail': 'Filial inexistente'}


@pytest.mark.asyncio
async def test_delete_user(client, usuario_teste, async_session):

    response = client.delete(f'/usuarios/{usuario_teste.id}')

    userbd = await async_session.scalar(select(User).where(User.id == usuario_teste.id))

    assert response.status_code == HTTPStatus.OK
    assert userbd is None


@pytest.mark.asyncio
async def test_usuario_inexistente(client, async_session, usuario_teste):

    response = client.get(f'/usuarios/{usuario_teste.id + 1}')

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json() == {'detail': 'Usuário inexistente'}


@pytest.mark.asyncio
async def test_filial_vinculada_usuario_inexistente(
    client, async_session, empresa_teste, filial_teste
):

    await async_session.refresh(empresa_teste)
    await async_session.refresh(filial_teste)

    response = client.post(
        '/usuarios',
        json={
            'nome': 'teste',
            'email': 'teste@example.com',
            'senha': 'teste123',
            'empresa_id': empresa_teste.id,
            'filial_id': filial_teste.id + 1,
            'perfil': Perfis.USUARIO_FILIAL,
        },
    )

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json() == {'detail': 'Filial inexistente'}


@pytest.mark.asyncio
async def test_usuario_empresa_inexistente(
    client, async_session, empresa_teste, usuario_teste, filial_teste
):

    await async_session.refresh(empresa_teste)
    await async_session.refresh(usuario_teste)

    response = client.get('/usuarios', params={'empresa_id': empresa_teste.id + 1})

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json() == {'detail': 'Não existem usuários para esta empresa'}


@pytest.mark.asyncio
async def test_usuario_nao_vinculado_a_empresa(
    client, async_session, empresa_teste, usuario_teste, filial_teste
):

    await async_session.refresh(empresa_teste)
    await async_session.refresh(usuario_teste)

    response = client.get('/usuarios', params={'empresa_id': empresa_teste.id + 1})

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json() == {'detail': 'Não existem usuários para esta empresa'}


@pytest.mark.asyncio
async def test_usuario_email_duplicado(client, usuario_teste, async_session):

    response = client.post(
        '/usuarios',
        json={
            'nome': 'teste',
            'email': usuario_teste.email,
            'senha': 'teste123',
            'empresa_id': usuario_teste.empresa_id,
            'filial_id': usuario_teste.filial_id,
            'perfil': Perfis.USUARIO_FILIAL,
        },
    )

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {'detail': 'Email já cadastrado'}


@pytest.mark.asyncio
async def test_update_usuario_email_duplicado(
    client, usuario_teste, async_session, empresa_teste, filial_teste
):

    await async_session.refresh(usuario_teste)

    user = client.post(
        '/usuarios',
        json={
            'nome': 'teste',
            'email': 'teste_user@example.com',
            'senha': 'teste123',
            'empresa_id': usuario_teste.empresa_id,
            'filial_id': usuario_teste.filial_id,
            'perfil': Perfis.USUARIO_FILIAL,
        },
    )

    await async_session.refresh(usuario_teste)

    dados = {'email': usuario_teste.email}

    response = client.patch(f'/usuarios/{user.json()["id"]}', json=dados)

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {'detail': 'Email já cadastrado'}



@pytest.mark.parametrize(
    ('client', 'perfil_requisitado', 'http_esperado'),
    [
        # Usuário chave
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_APOIO, HTTPStatus.OK),
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_CORPORATIVO, HTTPStatus.OK),
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_FILIAL, HTTPStatus.OK),
        (Perfis.USUARIO_CHAVE, Perfis.OPERADOR, HTTPStatus.OK),

        # Usuário apoio
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_CORPORATIVO, HTTPStatus.OK),
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_FILIAL, HTTPStatus.OK),
        (Perfis.USUARIO_APOIO, Perfis.OPERADOR, HTTPStatus.OK),

        # Usuário corporativo não pode criar usuários
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_CORPORATIVO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_FILIAL, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.OPERADOR, HTTPStatus.FORBIDDEN),

        # Usuário filial não pode criar usuários
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_CORPORATIVO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_FILIAL, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.OPERADOR, HTTPStatus.FORBIDDEN),

        # Operador não pode criar usuários
        (Perfis.OPERADOR, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.USUARIO_CORPORATIVO, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.USUARIO_FILIAL, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.OPERADOR, HTTPStatus.FORBIDDEN),
    ],
    indirect=['client'],
)
@pytest.mark.parametrize(
    'usuario_teste',
    [Perfis.USUARIO_FILIAL],
    indirect=True,
)
@pytest.mark.asyncio
async def test_verificar_autorizacoes_update_user(
    client, 
    async_session,
    usuario_teste,
    perfil_requisitado,
    http_esperado,
    empresa_teste,
    filial_teste
):

    dados = {
    'nome': 'usuario_teste',
    'email': 'test_email@xample.com.br',
    'perfil': perfil_requisitado.value,
    'senha': 'senha_example',
    'empresa_id': empresa_teste.id,
    'filial_id': filial_teste.id
    }
        
    response = client.patch(f"/usuarios/{usuario_teste.id}", json=dados)

    assert response.status_code == http_esperado, response.json()

    if response.status_code == HTTPStatus.OK:
        stmt = select(User).where(User.id == response.json()['id'])
        user = await async_session.scalar(stmt)
        assert user is not None
        assert perfil_requisitado == user.perfil

    elif response.status_code == HTTPStatus.FORBIDDEN:
        stmt = select(User).where(User.email == dados['email'])
        user = await async_session.scalar(stmt)
        assert user is None



@pytest.mark.parametrize(
    ('client', 'usuario_teste', 'http_esperado'),
    [
        # Usuário chave
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_APOIO, HTTPStatus.OK),
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_CORPORATIVO, HTTPStatus.OK),
        (Perfis.USUARIO_CHAVE, Perfis.USUARIO_FILIAL, HTTPStatus.OK),
        (Perfis.USUARIO_CHAVE, Perfis.OPERADOR, HTTPStatus.OK),

        # Usuário apoio
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_CORPORATIVO, HTTPStatus.OK),
        (Perfis.USUARIO_APOIO, Perfis.USUARIO_FILIAL, HTTPStatus.OK),
        (Perfis.USUARIO_APOIO, Perfis.OPERADOR, HTTPStatus.OK),

        # Usuário corporativo não pode criar usuários
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_CORPORATIVO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.USUARIO_FILIAL, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_CORPORATIVO, Perfis.OPERADOR, HTTPStatus.FORBIDDEN),

        # Usuário filial não pode criar usuários
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_CORPORATIVO, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.USUARIO_FILIAL, HTTPStatus.FORBIDDEN),
        (Perfis.USUARIO_FILIAL, Perfis.OPERADOR, HTTPStatus.FORBIDDEN),

        # Operador não pode criar usuários
        (Perfis.OPERADOR, Perfis.USUARIO_CHAVE, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.USUARIO_APOIO, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.USUARIO_CORPORATIVO, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.USUARIO_FILIAL, HTTPStatus.FORBIDDEN),
        (Perfis.OPERADOR, Perfis.OPERADOR, HTTPStatus.FORBIDDEN),
    ],
    indirect=['client', 'usuario_teste'],
)


@pytest.mark.asyncio
async def test_verificar_autorizacoes_update_user_nome(
    client, 
    async_session,
    usuario_teste,
    http_esperado,
    empresa_teste,
    filial_teste
):

    dados = {
    'nome': 'usuario_teste',
    'email': 'test_email@xample.com.br',
    }        

    
    response = client.patch(f"/usuarios/{usuario_teste.id}", json=dados)

    assert response.status_code == http_esperado, response.json()

    if response.status_code == HTTPStatus.OK:
        stmt = select(User).where(User.id == response.json()['id'])
        user = await async_session.scalar(stmt)
        assert user is not None
        

    elif response.status_code == HTTPStatus.FORBIDDEN:
        stmt = select(User).where(User.email == dados['email'])
        user = await async_session.scalar(stmt)
        assert user is None



<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <img src="docs/assets/logo-light.svg" alt="OpenDevOps AI" width="520">
  </picture>
</p>

[![CI](https://github.com/victorftww/opendevops-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/victorftww/opendevops-ai/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/victorftww/opendevops-ai?include_prereleases)](https://github.com/victorftww/opendevops-ai/releases) [![MIT](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE) ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB) ![Status](https://img.shields.io/badge/status-public%20beta-orange)

# OpenDevOps AI

**Console local para monitorar uma VPS Linux e preparar diagnósticos assistidos por IA.**

[English](README.md) · [Segurança](SECURITY.md) · [Roadmap](docs/roadmap.md)

Projeto independente em versão inicial (0.4.0-beta.1), sem afiliação à OpenAI. A proposta é ajudar desenvolvedores que administram várias aplicações em servidores pequenos, sem conceder acesso root nem execução livre de comandos a agentes de IA.

## Demonstração

![Painel de monitoramento com dados fictícios](docs/assets/dashboard-demo.png)

*Captura do frontend da beta com respostas simuladas da API. Não representa um servidor real.*

![Catálogo de projetos fictícios](docs/assets/projects-demo.png)

**Validação inicial:** 30 testes automatizados passaram na VPS Ubuntu 24.04 e a primeira execução do CI passou em Python 3.10–3.13. O piloto registrou aproximadamente 15 MiB de memória contabilizada pelo Systemd; não é um benchmark padronizado.

## O que já existe

- CPU, memória, swap, disco raiz, uptime e carga reais do Linux.
- Painel web responsivo com atualização a cada dez segundos e histórico persistente local de até 30 dias.
- Coleta independente do navegador a cada 30 segundos, SQLite, taxas de rede, principais processos e histórico de alterações dos alertas locais.
- Consulta a serviços Systemd e inventários opcionais de Docker e PM2, conforme as permissões da conta atual.
- Diagnóstico local baseado em regras, consulta a logs com mascaramento parcial, exportação JSON e contexto com nomes de serviços removidos para compartilhar com agentes como Codex.
- Integração opcional com a API Responses da OpenAI, mediante consentimento a cada envio, sem executar a resposta do modelo. Pode gerar cobrança independente da assinatura.
- Reinício apenas de serviços Systemd do próprio usuário explicitamente permitidos, com autenticação, confirmação, intervalo mínimo e auditoria local. Desabilitado por padrão.

## Executar na VPS

Requisitos: Linux e Python 3.10 ou superior. Use uma conta comum, **não root**. O aplicativo não abre portas públicas e não requer instalação de dependências de execução.

```bash
git clone https://github.com/victorftww/opendevops-ai.git
cd opendevops-ai
export OPENDEVOPS_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Consulte em privado para autenticar no navegador; não compartilhe.
printf '%s\n' "$OPENDEVOPS_TOKEN"
python3 -m opendevops --config examples/config.json serve
```

No PowerShell do Windows, abra um túnel SSH substituindo usuário e endereço:

```powershell
ssh -N -L 8765:127.0.0.1:8765 USUARIO@IP_DA_VPS
```

Acesse `http://127.0.0.1:8765` no navegador do Windows. Mantenha o túnel aberto. Se a porta local estiver ocupada, use outro número em ambos os lados e no parâmetro `--port` do aplicativo. Não exponha o servidor HTTP diretamente à internet.

Edite uma cópia de `examples/config.json` para acompanhar seus serviços reais. O exemplo não pressupõe que nginx ou PostgreSQL estejam instalados. O servidor HTTP exige um token forte (ao menos 24 caracteres ASCII seguros para URL):

```bash
export OPENDEVOPS_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3 -m opendevops --config examples/config.json serve
```

Guarde o valor do token em local privado para autenticar no navegador; não publique nem registre esse valor em logs.

## Próximos passos

Esta versão não implementa deploy automatizado, backups, monitoramento de múltiplos servidores, alertas externos ou alterações de repositórios GitHub. Veja o roadmap. Teste inicialmente em ambiente isolado. Nenhuma certificação ou auditoria externa foi realizada.

```bash
python3 -m unittest discover -s tests -v
```

Licença MIT (ver LICENSE). As contribuições são bem-vindas. Não compartilhe logs reais, tokens ou dados privados em issues.

### Projetos (v0.3)

Adicione a chave `projects` à configuração local para agrupar serviços já monitorados. Exemplo: `{"services":["nginx.service"],"projects":[{"name":"Aplicação web","services":["nginx.service"],"repository":"example/example","checks":["http://127.0.0.1:8080/health"]}]}`. Substitua os valores pelos serviços e endereços reais. Reinicie somente o OpenDevOps após editar. Exige token. O catálogo não é editável pelo navegador. Os links do GitHub, por si só, não consultam sua API; a consulta manual opcional é descrita abaixo. As verificações HEAD são opcionais, sem credenciais, proxy ou redirecionamentos; 2xx significa sucesso. Até oito URLs, com pausa de 60 segundos entre rodadas. Configure somente endereços confiáveis e autorizados; nenhum endereço é consultado por padrão. O resultado das verificações não é persistido. O painel mostra também RSS e CPU média do próprio OpenDevOps (diferentes da memória total contabilizada pelo Systemd).

### Beta 0.4: GitHub e instalação local

Configure `"github_enabled": true` no JSON local para permitir consulta manual, com consentimento, dos repositórios cadastrados. O GitHub recebe o nome do repositório e, se configurado, `OPENDEVOPS_GITHUB_TOKEN` com permissões mínimas de leitura. A consulta retorna branch padrão, estrelas, até três commits e cinco PRs abertos. Não altera repositórios, não acompanha CI/CD e não executa deploys. A consulta a um repositório público real também foi validada em uma VPS Ubuntu 24.04. Repositórios privados e o fluxo GitHub pelo navegador ainda não foram validados de ponta a ponta; os testes automatizados simulam a rede.

Para uma instalação nova sem root, execute `bash scripts/install-local.sh` na pasta extraída e depois `~/.local/share/opendevops-ai/start.sh`. O instalador não sobrescreve instalações, não configura Systemd nem firewall. Consulte o token de forma privada em `~/.config/opendevops-ai/environment`. Não use esse instalador para atualizar o piloto existente. Para desinstalar, encerre o processo e remova apenas as pastas dedicadas `~/.local/share/opendevops-ai` e `~/.config/opendevops-ai`, após backup; histórico separado em `~/.local/state/opendevops`.

A opção de lembrar nesta aba guarda o token em sessionStorage por até oito horas (controle no cliente), até sair ou fechar a aba; restauração de abas pode mantê-lo. Não é sessão autenticada no servidor nem revogação do token. Use apenas em dispositivo confiável ou mantenha desmarcada.

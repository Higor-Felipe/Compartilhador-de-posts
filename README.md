# 📢 Compartilhador Automático de Grupos do Facebook

Aplicação desktop para Windows desenvolvida em Python que automatiza o compartilhamento de postagens em múltiplos grupos do Facebook nos quais a sua conta participa. Conta com interface gráfica local moderna, suporte a múltiplas postagens, rotação diária inteligente, controle de intervalos e isolamento de sessão.

---

> [!WARNING]
> **Aviso Legal e Termos de Uso:**
> Automatizar interações no Facebook pode violar as políticas e os Termos de Serviço da Meta, podendo acarretar restrições temporárias ou suspensão da conta. Muitos grupos também possuem regras rígidas contra divulgação e links externos.
> Utilize com moderação, respeite os intervalos recomendados e assuma total responsabilidade pelo uso da ferramenta.

---

## ✨ Funcionalidades

- **Múltiplos Links:** Permite colar de 1 a 3 links de postagens simultaneamente.
- **Distribuição Inteligente de Links:**
  - **Dividir:** Reparte a cota diária de envios entre os links cadastrados (ex.: limite de 10 compartilhamentos com 3 links → 4, 3 e 3).
  - **Alternar:** Publica um link diferente por dia, alternando automaticamente a cada nova data.
- **Prevenção de Repetição:** Cada grupo recebe no máximo um compartilhamento por execução, garantindo que o mesmo link não seja enviado repetidas vezes para o mesmo grupo.
- **Limites e Intervalos Seguros:**
  - Limite diário configurável por conta.
  - Intervalo dinâmico personalizável (mínimo e máximo em segundos) com sorteio de tempo a cada grupo, simulando ritmo humano.
- **Multi-contas:** Histórico, contadores do dia e listas de grupos salvos separadamente por conta do Facebook.
- **Troca Rápida de Conta:** Ao término da rodada, o programa pergunta se deseja trocar de conta (deslogar) ou manter a atual.
- **Trabalhe Enquanto o Programa Roda:** A automação controla o navegador internamente via CDP (Chrome DevTools Protocol), sem bloquear o mouse nem o teclado do computador.
- **Botão Parar Imediato:** Interrompe a operação a qualquer instante com resposta ágil.

---

## 📋 Pré-requisitos

- **Sistema Operacional:** Windows 10 ou 11 (64 bits).
- **Navegador:** [Google Chrome](https://www.google.com/chrome/) ou [Microsoft Edge](https://www.microsoft.com/edge) instalado.
- **Para rodar pelo código fonte:** [Python 3.10+](https://www.python.org/) e `pip`.

---

## 🚀 Instalação e Execução

### Opção 1: Rodando pelo Código Fonte

1. **Clone o repositório:**
   ```bash
   git clone https://github.com/SEU_USUARIO/compartilhador-facebook.git
   cd compartilhador-facebook
   ```

2. **Crie e ative um ambiente virtual:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   ```

3. **Instale as dependências:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Inicie a aplicação:**
   ```bash
   python main.py
   ```
   *(Ou execute diretamente o atalho `iniciar.bat` no Windows)*

> Para rodar apenas o servidor backend sem abrir a janela da interface:
> ```bash
> python main.py --sem-janela
> ```

---

## 📦 Como Gerar o Arquivo Executável (`.exe`)

O projeto já inclui um script automatizado para empacotar a aplicação em um executável autônomo e portátil:

1. Dê dois cliques no arquivo **`build_exe.bat`** (ou execute no terminal):
   ```powershell
   .\build_exe.bat
   ```
2. Ao concluir, o arquivo final estará disponível na pasta:
   ```
   dist\CompartilhadorFB.exe
   ```
*(Esse `.exe` é independente e pode ser copiado para qualquer PC com Windows que tenha o Chrome ou Edge instalado).*

---

## 🖥️ Como Usar

1. Abra a aplicação (pelo `.exe`, `iniciar.bat` ou `python main.py`).
2. Cole os links das postagens desejadas no campo indicado.
3. Clique em **Configurações** se desejar ajustar:
   - Modo de distribuição (*Dividir* ou *Alternar*).
   - Limite diário de compartilhamentos.
   - Intervalos de pausa entre postagens.
4. Clique em **Iniciar**.
5. **No primeiro acesso:** Uma janela do navegador será aberta. Faça o login na sua conta do Facebook e conclua a verificação em duas etapas se for solicitada. O sistema detectará o login automaticamente e iniciará as publicações.
6. Acompanhe o progresso na barra de status ou clique em **Ver detalhes** para visualizar o log em tempo real.

---

## 🏗️ Estrutura do Projeto

```
compartilhador-facebook/
├── main.py                # Ponto de entrada: inicia o servidor local e abre a janela
├── requirements.txt       # Dependências Python (Playwright)
├── iniciar.bat            # Atalho rápido para rodar via terminal
├── build_exe.bat          # Script de geração do executável com PyInstaller
│
├── front/                 # INTERFACE DO USUÁRIO
│   ├── index.html         # Estrutura HTML da interface
│   ├── style.css          # Estilização visual moderna
│   └── app.js             # Lógica da interface, formulários e polling de status
│
└── back/                  # LÓGICA E BACKEND
    ├── __init__.py        # Marcador de pacote Python
    ├── servidor.py        # Servidor HTTP local seguro e rotas da API
    ├── controlador.py     # Gerenciamento de tarefas em segundo plano e validações
    ├── motor.py           # Orquestração do ciclo de automação e divisão de links
    ├── publicador.py      # Automação de digitação e publicação nos grupos
    ├── facebook.py        # Autenticação, detecção de login e listagem de grupos
    ├── navegador.py       # Descoberta de navegadores instalados e modo app
    ├── estado.py          # Persistência de contadores diários e histórico por conta
    ├── config.py          # Constantes, diretórios e configurações salvas
    └── utils.py           # Sistema de logs, controle de parada e suspensão de energia
```

### Fluxo de Comunicação:

```
  Janela (Front) ──HTTP Local──► Servidor HTTP ──► Controlador ──► Motor ──► Facebook / Publicador
    index.html                    (API JSON)        (Threads)      (Playwright → Chrome / Edge)
    app.js ◄── Consulta estado a cada 1s ──────────────┘
```

---

## 💾 Armazenamento de Dados

Para não depender da pasta de instalação e manter as credenciais seguras, os dados locais e de sessão são salvos em:
`%APPDATA%\CompartilhadorFB\`

| Arquivo / Diretório | Função |
| :--- | :--- |
| `config.json` | Lembra as últimas preferências e links preenchidos na tela. |
| `estado.json` | Registra contadores diários, rotação e histórico de grupos já enviados (por conta). |
| `grupos.json` | Cache com a lista dos seus grupos para evitar recarregamento demorado. |
| `registro.log` | Histórico de ações e erros para diagnóstico. |
| `perfil_navegador/` | Perfil isolado onde a sessão do Facebook fica salva. |
| `debug_*.png` | Capturas de tela automáticas geradas caso ocorra alguma falha ao tentar publicar. |

---

## ❓ Solução de Problemas

| Situação | Causa Provável / Solução |
| :--- | :--- |
| **"Não encontrei o Google Chrome nem o Microsoft Edge"** | Certifique-se de que o Chrome ou o Edge esteja instalado no local padrão do Windows. |
| **Facebook pede login repetidamente** | Realize o login diretamente na janela do navegador que o programa abriu (e não em uma janela avulsa) e não a feche. |
| **Publicação não conclui ou trava** | Mantenha a janela do navegador aberta (pode deixá-la atrás de outras, mas **não minimizada**, pois o navegador pausa a execução em segundo plano). |
| **Grupo ignorado** | Grupos que exigem aprovação prévia de posts ou não possuem campo aberto de escrita são pulados automaticamente. |
| **Alerta do Windows SmartScreen no .exe** | Normal para executáveis gerados com PyInstaller sem certificado digital pago. Basta clicar em *"Mais informações"* ➔ *"Executar assim mesmo"*. |

---

## 📄 Licença

Este projeto é disponibilizado para fins educacionais e de automação pessoal. Consulte a licença ou adapte conforme suas necessidades.

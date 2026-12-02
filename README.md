# Giz

O Giz usa React, Django e PostgreSQL. O acesso é por e-mail e senha. Coordenação e diretoria podem cadastrar a estrutura escolar, e a diretoria configura as regras de avaliação.

## Requisitos

- Windows com Python 3.12 e Node.js 24 LTS com npm.
- WSL com Docker e Docker Compose em execução.

## Executar localmente

No PowerShell, na raiz do projeto, copie o arquivo de configuração:

```powershell
Copy-Item .env.example .env
```

Preencha `DJANGO_SECRET_KEY` no `.env` com um valor aleatório próprio. Gere uma senha de 64 caracteres hexadecimais para `POSTGRES_PASSWORD`:

```powershell
py -3.12 -c "import secrets; print(secrets.token_hex(32))"
```

Copie a saída para `POSTGRES_PASSWORD` no `.env`. O formato hexadecimal evita que o Docker Compose e o Django interpretem caracteres especiais de formas diferentes. Suba o banco pelo Docker do WSL:

```powershell
wsl docker compose up -d --wait postgres
```

No mesmo terminal, prepare e inicie o backend no Windows:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Set-Location backend
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py runserver
```

Em outro terminal PowerShell, a partir da raiz do projeto, inicie o frontend:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Abra [o Giz](http://localhost:5173) para entrar com uma conta existente. Para preparar um usuário local, abra o shell do Django em `backend/`:

```powershell
..\.venv\Scripts\python.exe manage.py shell
```

```python
from getpass import getpass
from contas.models import Usuario

Usuario.objects.create_user(
    username="aluno-local",
    first_name="Aluno",
    email="aluno@example.com",
    password=getpass("Senha: "),
    perfil=Usuario.Perfil.ALUNO,
)
```

Contas antigas sem e-mail precisam de um endereço para entrar. Se a migração apontar e-mails duplicados, atribua endereços distintos às contas afetadas antes de rodar `migrate` novamente. O login não diferencia maiúsculas e minúsculas no e-mail.

Se a migração apontar um perfil inválido em uma conta existente, ajuste-o para aluno, professor, coordenação ou diretoria antes de rodar `migrate` novamente.

A página [Saúde do Giz](http://localhost:5173/saude) consulta `/api/saude/` pelo proxy do Vite, que encaminha as requisições ao Django na porta 8000. O Django consulta o PostgreSQL em `localhost:5432` e retorna `{"status": "ok"}` quando o banco está disponível ou HTTP 503 quando está indisponível.

## Preparar a gestão escolar

Em `backend/`, depois de aplicar as migrações, crie o superusuário do Django:

```powershell
..\.venv\Scripts\python.exe manage.py createsuperuser
```

Abra o [admin do Django em 127.0.0.1](http://127.0.0.1:8000/admin/) e entre com o nome de usuário e a senha do superusuário. Use esse endereço para manter a sessão do admin separada da sessão do Giz em `localhost`.

1. Em **Escolas**, adicione a escola. A média mínima, os pontos de atividades e os pontos da prova começam em **5,0** cada.
2. Em **Usuários**, adicione a primeira conta com perfil **Diretoria**, e-mail e senha inicial. Para testar o acesso da coordenação, crie também uma conta com perfil **Coordenação**.
3. No [Giz](http://localhost:5173), entre com o e-mail de uma dessas contas e abra **Gestão escolar**. Cadastre anos letivos, bimestres, turmas, disciplinas, professores, alunos, vínculos docentes e matrículas. A diretoria também pode abrir **Regras de avaliação** e alterar os valores.

## Publicar e consultar atividades e provas

No perfil **Professor**, abra **Atividades e provas**, escolha uma turma, disciplina e bimestre e consulte o saldo antes de publicar. Cada período aceita uma prova por turma e disciplina. A prova recebe o valor configurado no momento da publicação e mantém esse valor ao mudar de período. O perfil **Aluno** usa a mesma tela para consultar as publicações das turmas em que está matriculado.

## Lançar e consultar notas

Em **Atividades e provas**, o professor abre **Lançar notas** na publicação e salva as notas dos alunos matriculados na turma. Zero é uma nota válida. Campos em branco de alunos ainda sem nota podem ficar para outro lançamento.

O aluno consulta **Minhas notas**, enquanto coordenação e diretoria consultam **Notas da escola**. Uma publicação com notas pode ter seu título, descrição e data corrigidos. O valor precisa continuar pelo menos igual à maior nota já lançada, e a publicação mantém turma, disciplina, bimestre e tipo.

## Consultar o boletim

O aluno abre **Meu boletim** para ver as próprias notas por disciplina e bimestre. Coordenação e diretoria abrem **Boletim por turma** e escolhem uma turma. O boletim soma as notas lançadas de atividades e da prova. Quando a diretoria altera a média mínima, o boletim recalcula a situação com a regra vigente e preserva as notas lançadas.

## Registrar e consultar frequência

No perfil **Professor**, abra **Chamada**, selecione a turma e a disciplina e informe a data. Marque **Presente** ou **Falta** para cada aluno que quiser registrar. Para corrigir, abra a mesma chamada e altere a situação. Alunos sem marcação ficam sem registro.

Alunos veem suas próprias faltas em **Minhas faltas**. Coordenação e diretoria consultam as marcações em **Frequência por turma**.

## Compartilhar materiais de apoio

Em **Materiais de apoio**, o professor seleciona uma turma e disciplina em que atua e publica um link HTTP ou HTTPS com título e descrição opcional. O professor pode editar esses campos. Os alunos consultam os materiais das turmas em que estão matriculados.

## Transferir um aluno entre turmas

Em **Gestão escolar → Transferir aluno**, a coordenação ou a diretoria escolhe a matrícula de origem,
a turma de destino no mesmo ano letivo e a data de vigência. Na data informada, o aluno passa a
constar na chamada da turma de destino. Notas e frequências anteriores conservam a turma e a
disciplina em que foram registradas. O aluno consulta as notas e a frequência das duas turmas em
**Meu boletim**. Se já houver chamada registrada para o aluno na origem, escolha uma vigência
posterior à marcação mais recente.

## Consultar o calendário escolar

Em **Calendário escolar**, coordenação e diretoria cadastram dias letivos, eventos gerais ou por
turma e aulas previstas por turma, disciplina e data. A opção **Cancelar ou remarcar** dispensa
a chamada na data original. Quando a gestão informa uma reposição, ela aparece no calendário
da mesma turma como uma nova aula prevista. As marcações anteriores da aula cancelada ficam
disponíveis na chamada para consulta.

Alunos consultam os eventos gerais do seu ano letivo e as datas das turmas em que estão
matriculados na data do item. Professores consultam o calendário das turmas em que atuam.

## Registrar o diário de classe

Em **Diário de classe**, o professor encontra as aulas previstas da sua turma e disciplina,
registra ou corrige o conteúdo e abre a chamada da data correspondente. Coordenação e
diretoria filtram o diário por turma, disciplina e período e consultam a situação da chamada.

## Entregar e corrigir atividades

Ao publicar uma atividade, o professor pode indicar um prazo para receber entregas em texto.
O aluno entrega uma vez até o fim do dia informado, no horário de São Paulo. Em **Entregas e notas**,
o professor abre a resposta e usa o lançamento existente. O aluno acompanha a entrega e consulta
a nota em **Atividades e provas** e em **Meu boletim**.

## Gerenciar acessos de responsáveis

Em **Vínculos de responsáveis**, a diretoria cadastra a conta individual e, após conferir o
prontuário e a documentação, registra o vínculo. A diretoria pode restringir áreas conforme
uma decisão judicial, encerrar o vínculo individual ou registrar o fundamento da continuidade
após a maioridade. O responsável consulta somente as áreas permitidas em **Acompanhamento escolar**.

## Publicar avisos escolares

Em **Avisos escolares**, coordenação e diretoria publicam avisos para toda a escola ou para
turmas selecionadas. A lista mostra a data e o público. Um aviso com data futura fica disponível
na data indicada. Alunos e responsáveis consultam os
avisos disponíveis conforme a turma, a vigência do vínculo e as áreas autorizadas.

## Imprimir o boletim

Abra o boletim individual e selecione **Imprimir boletim**. Na gestão, escolha primeiro uma turma
e um aluno. O documento imprime as mesmas notas da consulta, com as turmas e os períodos de
matrícula identificados, e oculta os controles na prévia do navegador.

## Recuperação e fechamento anual

A média anual de cada disciplina é a média simples das notas bimestrais, com uma casa decimal
(0,05 arredonda para cima). Um bimestre sem nota deixa a disciplina pendente, enquanto zero conta
como nota. Em **Recuperação**, o professor registra a nota de quem ficou abaixo da média mínima nas
turmas e disciplinas em que atua. A nota final passa a ser (média anual + recuperação) ÷ 2, sem
ficar abaixo da média anual. Enquanto a recuperação não é registrada, a disciplina fica pendente.
Frequência abaixo de 75% das chamadas registradas no ano reprova. Após uma transferência, contam as
notas de todas as turmas do ano. Um bimestre com notas em duas turmas fica pendente para conferência.

Em **Resultado anual**, coordenação e diretoria escolhem uma turma e conferem a apuração, as
recuperações e as pendências. A diretoria fecha os resultados sem pendência. O fechamento guarda as
notas, a regra, o autor e a data, não se repete e não muda com alterações posteriores nas regras.
O aluno consulta o próprio resultado, e o responsável o vê em **Acompanhamento escolar** quando o
boletim e a frequência estão liberados.

## Emitir documentos da secretaria

Em **Documentos da secretaria**, coordenação e diretoria escolhem o documento:

- **Ficha individual:** escolha a turma e o aluno. O período é o ano letivo da turma. A ficha mostra as
  turmas do ano com as transferências, as notas bimestrais, a média, a recuperação, a nota final, as
  aulas com marcação do aluno, as faltas e o resultado de cada disciplina.
- **Ata de resultados finais:** escolha a turma, que define o ano. A ata lista os alunos em ordem
  alfabética e numerada, com a nota final e o resultado de cada disciplina. Alunos transferidos para
  outra turma ou que saíram da escola aparecem com a data e sem resultado.
- **Histórico escolar:** escolha a turma e o aluno e, se quiser, o primeiro e o último ano. O histórico
  reúne os anos letivos do aluno no Giz, com as turmas, as transferências, a nota final e o resultado
  de cada disciplina e a frequência anual.

Os documentos usam só os resultados fechados em **Resultado anual**. Antes da emissão, a tela lista os
dados faltantes, como disciplina sem fechamento ou aluno sem data de nascimento, e a impressão fica
bloqueada até que sejam resolvidos. Nada é preenchido com zero ou aprovação presumida. A impressão
traz linhas para local, data e assinaturas da secretaria e da direção.

Regras provisórias do MVP, sem modelo oficial de uma escola real:

- Campos obrigatórios: nome da escola, nome e data de nascimento do aluno e o resultado fechado de
  cada disciplina das turmas em que o aluno continua matriculado no fim do ano (ou da última turma, se
  ele saiu). Uma disciplina que só existia na turma de origem de uma transferência entra no documento
  apenas se tiver resultado fechado. As disciplinas e os alunos seguem a ordem alfabética, sem
  diferenciar acentos e maiúsculas.
- A frequência é a anual do aluno, guardada no fechamento, e aparece uma vez por ano. Aulas e faltas por
  disciplina na ficha contam as marcações registradas; sem chamada, aparecem como **—**.
- Resultado final do aluno no ano: reprovado por frequência se alguma disciplina tiver esse resultado;
  senão, reprovado se alguma disciplina estiver reprovada; senão, aprovado. Exemplo: Matemática
  aprovada após recuperação e Português aprovada resultam em **Aprovado**; com Português reprovada, o
  resultado é **Reprovado**.
- Um ano em que o aluno saiu da escola sem transferência interna aparece como **Saída em dd/mm/aaaa**,
  sem resultado e sem exigir fechamento.
- Anos cursados fora do Giz não constam no histórico, que informa essa limitação.
- As assinaturas são feitas à mão no documento impresso.

## Acompanhar pendências no painel da coordenação

Em **Painel da coordenação**, coordenação e diretoria filtram as pendências por turma, disciplina,
professor e período (datas da aula ou da avaliação) e usam **Atualizar painel** para recarregar. Sem
período informado, o painel mostra as pendências desde 1º de janeiro do ano corrente.

- **Chamadas pendentes:** aulas previstas no calendário com data anterior a hoje, no horário de São Paulo.
  Aulas canceladas não entram; reposições entram na própria data. A chamada aparece **ausente** sem
  nenhuma marcação e **incompleta** quando faltam marcações dos alunos matriculados na turma naquela data.
  O item informa quantos alunos foram marcados e abre a aula no **Diário de classe**.
- **Notas atrasadas:** atividades e provas com o prazo de lançamento vencido e alunos ainda sem nota. Zero
  lançado conta como nota registrada. Numa atividade com entrega, só conta quem entregou, porque o professor
  lança nota apenas para quem entregou. O item informa quantas notas foram lançadas e abre as notas daquela
  avaliação em **Notas da escola**.

Assim que o professor completa a chamada ou lança a nota, a pendência sai do painel na próxima atualização.

Regra provisória do MVP para o prazo de lançamento: a diretoria define, em **Regras de avaliação**, quantos
dias corridos o professor tem para lançar as notas (padrão 7, de 1 a 90). O prazo vale para toda a escola,
conta a partir da data da atividade ou prova (ou do dia da publicação, se ela foi publicada depois) e não
depende do prazo de entrega do aluno. A nota fica atrasada a partir do dia seguinte ao fim do prazo. Exemplo:
com 7 dias, uma prova de 01/03 publicada até essa data tem prazo até 08/03 e aparece como atrasada a partir de
09/03 se faltar alguma nota. O filtro por professor usa os vínculos docentes atuais.

Limitações conhecidas do MVP: uma matrícula cadastrada sem data de início (matrícula comum, fora de
transferência) vale desde o começo do ano, como na chamada e no lançamento de notas. Por isso, matricular um
aluno no meio do ano faz as chamadas e as notas anteriores voltarem como pendentes. Na virada do ano, o
período padrão começa em 1º de janeiro; informe o período para ver pendências do ano anterior.

## Acompanhar indicadores no painel da diretoria

Em **Painel da diretoria**, a diretoria escolhe uma turma e o período (um bimestre ou o ano letivo inteiro) e
vê, por disciplina e para a turma toda, os indicadores e as quantidades usadas em cada cálculo. Só entram
registros com data anterior a hoje, no horário de São Paulo.

- **Desempenho:** aproveitamento = pontos obtidos ÷ pontos possíveis das notas lançadas. Zero lançado conta
  com 0 ponto obtido; nota ausente fica fora do cálculo e reduz a cobertura.
- **Cobertura de notas:** notas lançadas ÷ notas esperadas. Esperam nota os alunos matriculados na turma na
  data da publicação; numa atividade com entrega, só quem entregou.
- **Frequência:** taxa de presença = presenças ÷ marcações registradas nas aulas previstas e não canceladas do
  período. Aluno sem marcação não conta como falta.
- **Cobertura de frequência:** marcações registradas ÷ marcações esperadas, isto é, a soma dos alunos
  matriculados na data de cada aula prevista. Reposições contam na própria data; aulas canceladas não contam.

Os percentuais têm uma casa decimal. As coberturas são truncadas, para que só o registro completo apareça
como 100,0%; os demais indicadores são arredondados (0,05 sobe).

Cada indicador informa **Sem dados para calcular** quando nada foi registrado, **Resultado parcial** quando há
menos registros que o esperado e **Registros completos** quando tudo foi registrado.

Regra provisória do MVP, sem um indicador oficial da escola: a unidade de agregação é a disciplina na turma e
o período, somando os pontos e as marcações de todos os alunos. Exemplo de denominadores: numa turma com Ana,
Beto e Caio e uma atividade de 5 pontos, Ana tirou 4, Beto tirou 0 e Caio ainda está sem nota. A cobertura de
notas é 2 ÷ 3 = 66,6% (parcial) e o aproveitamento é 4 ÷ 10 = 40,0%. Numa aula com os três matriculados, Ana
presente e Beto com falta, a cobertura de frequência é 2 ÷ 3 = 66,6% e a taxa de presença é 1 ÷ 2 = 50,0%.

## Aplicar provas on-line

Em **Atividades e provas**, o professor abre **Preparar prova on-line** numa publicação do tipo prova. Ele
escreve as questões, define o valor de cada uma e informa a abertura e o encerramento, no horário de São Paulo.
A soma dos valores precisa ser igual ao valor da prova. Até a abertura, tudo pode ser alterado; depois dela,
só o encerramento, e nada muda depois do primeiro envio.

O aluno matriculado na turma abre **Abrir prova on-line**. Os enunciados aparecem a partir da abertura. Ele
responde, marca a confirmação e envia. O envio é único e registra a data e a hora. Repetir a mesma
confirmação devolve o mesmo envio, e respostas diferentes são recusadas.

O professor da turma e da disciplina corrige cada envio na mesma tela, com os pontos de cada questão. A nota
é a soma dos pontos e é gravada pelo lançamento de notas, então aparece uma única vez no boletim e nas
consultas do aluno e do responsável. O responsável vê só a nota. As respostas ficam visíveis apenas para o
próprio aluno e para o professor.

A nota de quem enviou a prova pelo Giz só muda pela correção. **Lançar notas** recusa alterá-la, para que a
nota seja sempre a soma dos pontos das questões. Depois de preparada, a prova on-line não pode ser cancelada
nem mudar de turma, disciplina, bimestre ou tipo; para desistir dela, exclua a publicação antes do primeiro
envio.

Regras provisórias do MVP:

- **Tipos de questão:** apenas dissertativas, com resposta em texto de até 5.000 caracteres. A correção é
  sempre manual.
- **Janela de aplicação:** data e hora de abertura e de encerramento definidas pelo professor. Exemplo: abre
  em 10/06 às 8h e encerra às 10h; um envio às 10h01 é recusado.
- **Retomada:** não há rascunho salvo. As respostas ficam na página até o envio e se perdem se ela for
  fechada antes. Dentro da janela, o aluno pode reabrir a prova e começar de novo enquanto não enviar.
- **Segunda chamada:** não é aplicada no Giz. O professor aplica a segunda chamada fora do sistema e lança a
  nota em **Lançar notas**. Aluno com nota lançada não pode mais enviar a prova on-line.

## Verificações

Em `backend/`, com o PostgreSQL em execução:

```powershell
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py test
```

Em `frontend/`, após `npm ci`:

```powershell
npm run lint
npm run build
```

# Inventário demonstrativo de certificados SAP

Projeto de portfólio em Python para analisar, **offline**, um inventário CSV fictício de certificados e sinalizar certificados expirados, próximos do vencimento, válidos e ainda não válidos. A data de referência e a janela de alerta são parametrizáveis. Não requer pacotes externos; usa somente a biblioteca padrão do Python.

> **Demonstração:** todos os registros do exemplo são inventados. Não inclua nomes, hosts, dados de clientes, certificados, chaves privadas ou qualquer informação operacional real neste repositório. Projeto demonstrativo criado com assistência de IA.

## Escopo e limites

- O CSV representa um inventário manual. **STRUST é mencionado somente como contexto de onde um profissional SAP Basis pode consultar manualmente informações para compor um inventário autorizado**; este programa não acessa STRUST nem se conecta a SAP, servidores, redes, APIs ou bancos de dados.
- O programa não lê, importa, armazena nem valida certificados X.509 ou chaves. Não faz teste TLS, validação de cadeia, assinatura, algoritmo, hostname, revogação (CRL/OCSP), trust, configuração ou conformidade.
- A classificação depende exclusivamente das datas registradas no CSV e da data de referência. Datas ou dados de inventário incorretos geram conclusões incorretas; confira as fontes e confirme os achados manualmente.
- Não substitui monitoramento, processos de gestão de certificados, controles de segurança, procedimentos de mudança ou análise de um profissional responsável. É uma demonstração técnica, não uma ferramenta pronta para produção.

## Requisitos

- Python 3.10 ou superior.
- Nenhuma dependência de terceiros; não há acesso à internet.

## Executar

A partir desta pasta:

```bash
python -m cert_inventory examples/inventario_demo.csv --as-of 2026-12-26 --warn-days 30
```

Opções:

```text
python -m cert_inventory CAMINHO.csv [--as-of YYYY-MM-DD] [--warn-days N] [--format table|json|csv]
```

- `--as-of`: data usada no cálculo, no formato ISO `AAAA-MM-DD`. Se omitida, usa a data local da máquina que executa o programa. Recomenda-se informar explicitamente a data para resultados reprodutíveis.
- `--warn-days`: janela inclusiva do alerta, em dias a partir da referência; padrão `30`, mínimo `0`.
- `--format`: saída legível (`table`, padrão), JSON (`json`) ou CSV enriquecido (`csv`). Na saída CSV, o resumo é enviado para `stderr`, mantendo os dados tabulares limpos em `stdout`.
- Erros de arquivo, cabeçalho, dados ou argumentos são informados sem produzir relatório parcial; erros de inventário retornam código de saída `2`.

## Regras de classificação

- **EXPIRADO:** `expires_on` é anterior à data de referência. Um certificado que expira **na própria data de referência** não é considerado expirado.
- **AINDA_NAO_VALIDO:** ainda não expirou, mas `valid_from` é posterior à data de referência.
- **VENCE_EM_BREVE:** está dentro da validade e `expires_on` é menor ou igual a `data de referência + warn-days` (limite inclusivo; inclui o dia de vencimento).
- **VALIDO:** está dentro da validade e expira depois do limite da janela.
- `days_remaining` é a diferença em dias corridos entre `expires_on` e a referência; pode ser negativo para expirados.
- Se um registro estiver simultaneamente expirado e com início de validade futuro, prevalece `EXPIRADO`.

O arquivo CSV precisa ter cabeçalho com estas colunas: `id,common_name,subject,issuer,valid_from,expires_on,environment,owner,notes`. `id` não pode se repetir; datas precisam estar em `AAAA-MM-DD`; `expires_on` não pode anteceder `valid_from`. Linhas vazias são ignoradas e campos obrigatórios vazios são rejeitados.

## Exemplo sintético

`examples/inventario_demo.csv` contém quatro registros integralmente fictícios, cobrindo expirado, próximo do vencimento, válido e ainda não válido. Para referência em 26/12/2026, com janela de 30 dias, o resumo esperado é: **4 total; 1 expirado; 1 vence em breve; 1 válido; 1 ainda não válido**.

## Testes

Na raiz do projeto:

```bash
python -m unittest discover -s tests -v
```

Os testes verificam leitura e validação do CSV, formatos de data, duplicidade, consistência das datas, limites inclusivos e classificações.

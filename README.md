# Consulta de Regime Tributário

## Executar a aplicação

No macOS, dê duplo clique em `iniciar.command` e mantenha a janela do Terminal aberta.

Ou, pelo Terminal:

```bash
python3 server.py
```

Abra `http://127.0.0.1:8011`. A página consulta os dados públicos de CNPJ e, quando necessário, a base local `data/regimes.db`.

## Atualizar Lucro Real e Lucro Presumido

Obtenha no diretório de regimes tributários da Receita Federal as URLs atuais dos arquivos ZIP e execute:

```bash
python3 import_regimes.py \
  --real-url 'URL_DO_ARQUIVO_LUCRO_REAL' \
  --presumido-url 'URL_DO_ARQUIVO_LUCRO_PRESUMIDO' \
  --reference-date 2026-07-10
```

O importador registra o CNPJ básico (os oito primeiros dígitos), pois o regime é da pessoa jurídica e pode abranger matriz e filiais. Execute a atualização mensalmente e mantenha a data de referência no resultado.

## Ordem de decisão

1. MEI e Simples Nacional retornados pela consulta pública atual;
2. Lucro Real ou Lucro Presumido confirmado na base oficial local;
3. Sem resultado: o sistema informa que não houve localização em fontes públicas — sem fazer inferência.

Não inclua credenciais do e-CAC, nem tente consultar dados protegidos sem autorização da empresa.

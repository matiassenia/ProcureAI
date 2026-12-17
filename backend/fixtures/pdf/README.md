# PDF ficticios para M3

Generar o regenerar desde la raíz con el entorno virtual activo:

```sh
python backend/scripts/generate_sample_pdfs.py
```

El script usa exclusivamente los TXT ficticios versionados y PyMuPDF. Produce A.pdf,
B.pdf, C.pdf y A2.pdf. A2 reutiliza exactamente los bytes de A, no una segunda
serialización. No son documentos reales ni salidas de un LLM.

import csv
import io
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
import pdfplumber

app = FastAPI(title="PDF to CSV & Summary API")


@app.post("/extract-csv")
async def extract_csv(file: UploadFile = File(...)):
    filename = (file.filename or "").lower()
    if not filename.endswith(".pdf") and file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")

    rows = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            if not pdf.pages:
                raise HTTPException(status_code=400, detail="PDF contains no pages.")

            for page in pdf.pages:
                for table in page.extract_tables():
                    for row in table:
                        cells = [(cell or "").strip() for cell in row]
                        if any(cells):
                            rows.append(cells)

            if not rows:
                for page_num, page in enumerate(pdf.pages, start=1):
                    text = page.extract_text() or ""
                    for line in text.splitlines():
                        clean = line.strip()
                        if clean:
                            rows.append([page_num, clean])
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read PDF (it may be corrupted, encrypted, or scanned): {exc}",
        )

    if not rows:
        raise HTTPException(
            status_code=422,
            detail="No extractable text or tables found. If this is a scanned PDF, OCR is required.",
        )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerows(rows)
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=extracted.csv"},
    )


@app.post("/summarize-csv")
async def summarize_csv(file: UploadFile = File(...)):
    filename = (file.filename or "").lower()
    if filename and not filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    content = raw_bytes.decode("utf-8", errors="replace")
    reader = list(csv.reader(io.StringIO(content)))

    if not reader:
        return {"total_rows": 0, "columns": [], "numeric_totals": {}}

    header = reader[0]
    data_rows = reader[1:]
    skip_cols = {"page", "pages", "page_number", "pageno"}

    numeric_sums = {col: 0.0 for col in header}
    numeric_counts = {col: 0 for col in header}

    for row in data_rows:
        for idx, col in enumerate(header):
            if idx >= len(row) or col.strip().lower() in skip_cols:
                continue
            val = row[idx].replace(",", "").replace("R", "").strip()
            try:
                num = float(val)
                numeric_sums[col] += num
                numeric_counts[col] += 1
            except ValueError:
                continue

    totals = {
        col: round(numeric_sums[col], 2)
        for col in header
        if numeric_counts[col] > 0
    }

    return {
        "total_rows": len(data_rows),
        "columns": header,
        "numeric_totals": totals,
    }
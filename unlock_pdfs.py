from pathlib import Path
from getpass import getpass

from pypdf import PdfReader, PdfWriter


def unlock_pdfs():
    folder = Path.cwd()
    pdf_files = sorted(folder.glob("*.pdf"))

    if not pdf_files:
        print("No PDF files found in the current directory.")
        return

    password = getpass("Enter PDF password: ")

    output_folder = folder / "unlocked"
    output_folder.mkdir(exist_ok=True)

    success = 0
    failed = 0
    skipped = 0

    for pdf_path in pdf_files:
        try:
            reader = PdfReader(pdf_path)

            if not reader.is_encrypted:
                print(f"[SKIP] {pdf_path.name} - Already unlocked")
                skipped += 1
                continue

            if not reader.decrypt(password):
                print(f"[FAIL] {pdf_path.name} - Incorrect password")
                failed += 1
                continue

            writer = PdfWriter()
            writer.append(reader)

            output_path = output_folder / pdf_path.name

            # Never overwrite an existing output file.
            if output_path.exists():
                print(f"[SKIP] {pdf_path.name} - Output already exists")
                skipped += 1
                continue

            # Write a new PDF without encryption.
            with output_path.open("xb") as output_file:
                writer.write(output_file)

            print(f"[OK]   {pdf_path.name}")
            success += 1

        except Exception as error:
            print(f"[FAIL] {pdf_path.name} - {error}")
            failed += 1

    print("\n--- Summary ---")
    print(f"Total files: {len(pdf_files)}")
    print(f"Unlocked: {success}")
    print(f"Skipped: {skipped}")
    print(f"Failed: {failed}")
    print(f"Output directory: {output_folder}")


if __name__ == "__main__":
    unlock_pdfs()
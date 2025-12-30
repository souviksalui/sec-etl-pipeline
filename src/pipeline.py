import pdfplumber
import pandas as pd
import re
import os

class FinancialReportPipeline:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.data = []

    def _clean_financial_number(self, value):
        """
        Internal helper: Converts financial string formats to float.
        Ex: "1,234" -> 1234.0
        Ex: "(500)" -> -500.0 (Accounting notation for negative)
        """
        if not isinstance(value, str):
            return value

        # 1. Cleanup noise
        clean_val = value.strip()

        # 2. Handle "Empty" indicators (dashes often used in finance for 0)
        if clean_val in ['-', '—', '', 'None']:
            return 0.0

        # 3. Check for parentheses (negative numbers)
        is_negative = False
        if '(' in clean_val and ')' in clean_val:
            is_negative = True
            clean_val = clean_val.replace('(', '').replace(')', '')

        # 4. Remove currency symbols and thousands separators
        clean_val = re.sub(r'[$,]', '', clean_val)

        try:
            float_val = float(clean_val)
            return -float_val if is_negative else float_val
        except ValueError:
            # Return original string if conversion fails (likely a row label)
            return value

    def extract_table(self, search_keyword="Total Assets", section_header="Balance Sheet"):
        """
        Iterates through pages to find the table containing specific financial keywords.
        """
        if not os.path.exists(self.pdf_path):
            raise FileNotFoundError(f"PDF not found at {self.pdf_path}")

        print(f"--- Scanning {self.pdf_path} ---")

        with pdfplumber.open(self.pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()

                # Heuristic: If page contains 'Balance Sheet' AND the specific line item
                if text and section_header in text and search_keyword in text:
                    print(f"Candidate page found: {i+1}")
                    tables = page.extract_tables()

                    for table in tables:
                        df = pd.DataFrame(table)
                        # Basic validation: Check if table contains keyword
                        if search_keyword in df.to_string():
                            print("Target table extracted.")
                            self._transform(df)
                            return
        print("No matching table found in PDF.")

    def _transform(self, df):
        """
        Internal helper: Cleans the extracted raw table data.
        """
        print("--- Transforming Data ---")

        # 1. Header Promotion (Heuristic: Check for '202' indicating year)
        if df.iloc[0].astype(str).str.contains('202').any():
            new_header = df.iloc[0]
            df = df[1:]
            df.columns = new_header

        # 2. Drop "Spacer" Columns
        df = df.replace(r'^\s*$', None, regex=True)
        df = df.dropna(axis=1, how='all')

        # 3. Clean Financial Numbers (Skip first column - Labels)
        for col in df.columns[1:]:
            df[col] = df[col].apply(self._clean_financial_number)

        # 4. Row Cleanup (Remove rows with empty labels)
        df = df.dropna(subset=[df.columns[0]])

        self.data = df
        print("Data transformed successfully.")

    def load(self, output_file="financial_data.csv"):
        if self.data is not None and not self.data.empty:
            self.data.to_csv(output_file, index=False)
            print(f"Success: Data saved to {output_file}")
        else:
            print("Warning: No data available to save.")


if __name__ == "__main__":
    pipeline = FinancialReportPipeline('tsla-20250930-gen.pdf')
    pipeline.extract_table(search_keyword="Total assets")
    pipeline.load()

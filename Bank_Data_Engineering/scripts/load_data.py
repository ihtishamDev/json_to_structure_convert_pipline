
import json
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb
from dotenv import load_dotenv


# --------------------------------------------------
# STEP 1: Load project settings
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT_DIR / "data" / "Bank_Data.json"

load_dotenv(PROJECT_DIR / ".env")


# --------------------------------------------------
# STEP 2: Read the JSON file
# --------------------------------------------------

def read_json_file():
    print("Reading JSON file...")

    with open(DATA_FILE, "r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError("The JSON file must contain a list of records.")

    print(f"Found {len(records)} records.")
    return records


# --------------------------------------------------
# STEP 3: Validate and transform records
# --------------------------------------------------

def transform_record(record):
    required_fields = [
        "isActive",
        "balance",
        "age",
        "eyeColor",
        "name",
        "gender",
        "company",
        "email",
        "phone",
        "address"
    ]

    if not isinstance(record, dict):
        raise ValueError("Each JSON record must be an object.")

    missing_fields = [
        field for field in required_fields
        if field not in record
    ]

    if missing_fields:
        raise ValueError(f"Missing fields: {missing_fields}")

    if not isinstance(record["isActive"], bool):
        raise ValueError("isActive must be true or false.")

    if not isinstance(record["age"], int):
        raise ValueError("age must be an integer.")

    try:
        cleaned_balance = Decimal(
            record["balance"].replace("$", "").replace(",", "").strip()
        )
    except (InvalidOperation, AttributeError):
        raise ValueError(
            f"Invalid balance: {record['balance']}"
        )

    return {
        "name": record["name"],
        "email": record["email"],
        "phone": record["phone"],
        "address": record["address"],
        "age": record["age"],
        "gender": record["gender"],
        "eye_color": record["eyeColor"],
        "company": record["company"],
        "is_active": record["isActive"],
        "balance": cleaned_balance
    }


# --------------------------------------------------
# STEP 4: Validate all records before loading
# --------------------------------------------------

def transform_all_records(records):
    print("Validating and transforming records...")

    cleaned_records = []
    seen_emails = set()

    for index, record in enumerate(records, start=1):
        try:
            cleaned = transform_record(record)

            email = cleaned["email"]

            if not email or not email.strip():
                raise ValueError("Email cannot be empty.")

            if email in seen_emails:
                raise ValueError(f"Duplicate email: {email}")

            seen_emails.add(email)
            cleaned_records.append((record, cleaned))

        except Exception as error:
            raise ValueError(
                f"Error in JSON record {index}: {error}"
            ) from error

    print(f"Successfully transformed {len(cleaned_records)} records.")
    return cleaned_records


# --------------------------------------------------
# STEP 5: Connect to PostgreSQL
# --------------------------------------------------

def get_database_connection():
    print("Connecting to PostgreSQL...")

    required_settings = [
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD"
    ]

    missing_settings = [
        setting for setting in required_settings
        if not os.getenv(setting)
    ]

    if missing_settings:
        raise ValueError(
            f"Missing database settings in .env: {missing_settings}"
        )

    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


# --------------------------------------------------
# STEP 6: Load data into PostgreSQL
# --------------------------------------------------

def load_records(cleaned_records):

    source_file = DATA_FILE.name

    with get_database_connection() as connection:
        with connection.cursor() as cursor:

            for original_record, cleaned in cleaned_records:

                # Insert original JSON into raw_imports
                cursor.execute(
                    """
                    INSERT INTO raw_imports
                        (source_file, raw_data)
                    VALUES (%s, %s)
                    ON CONFLICT (source_file, raw_data)
                    DO NOTHING
                    RETURNING raw_id;
                    """,
                    (source_file, Jsonb(original_record))
                )

                result = cursor.fetchone()

                if result:
                    raw_id = result[0]
                else:
                    # Reuse the existing raw record on reruns
                    cursor.execute(
                        """
                        SELECT raw_id
                        FROM raw_imports
                        WHERE source_file = %s
                          AND raw_data = %s;
                        """,
                        (source_file, Jsonb(original_record))
                    )

                    raw_id = cursor.fetchone()[0]

                # Insert cleaned data into customers
                cursor.execute(
                    """
                    INSERT INTO customers (
                        name,
                        email,
                        phone,
                        address,
                        age,
                        gender,
                        eye_color,
                        company,
                        is_active,
                        balance
                    )
                    VALUES (
                        %(name)s,
                        %(email)s,
                        %(phone)s,
                        %(address)s,
                        %(age)s,
                        %(gender)s,
                        %(eye_color)s,
                        %(company)s,
                        %(is_active)s,
                        %(balance)s
                    )
                    ON CONFLICT (email)
                    DO UPDATE SET
                        name = EXCLUDED.name,
                        phone = EXCLUDED.phone,
                        address = EXCLUDED.address,
                        age = EXCLUDED.age,
                        gender = EXCLUDED.gender,
                        eye_color = EXCLUDED.eye_color,
                        company = EXCLUDED.company,
                        is_active = EXCLUDED.is_active,
                        balance = EXCLUDED.balance;
                    """,
                    cleaned
                )

                # Mark the original record as processed
                cursor.execute(
                    """
                    UPDATE raw_imports
                    SET processing_status = 'PROCESSED'
                    WHERE raw_id = %s;
                    """,
                    (raw_id,)
                )

    # The connection context commits if all operations succeed.
    # If an operation fails, the transaction is rolled back.
    print("Data successfully loaded into PostgreSQL!")


# --------------------------------------------------
# STEP 7: Run the complete ETL pipeline
# --------------------------------------------------

def main():
    print("\n========== BANK DATA ETL STARTED ==========\n")

    records = read_json_file()

    cleaned_records = transform_all_records(records)

    load_records(cleaned_records)

    print("\n========== ETL COMPLETED ==========")
    print(f"Total records processed: {len(cleaned_records)}")


if __name__ == "__main__":
    main()


    
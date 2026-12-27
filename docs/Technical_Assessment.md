
# Data Engineering Technical Assessment
## Hybrid Platform Design, Optimization & Excel Data Pipeline

## Part 1: Architecture & Modeling Challenge

### Task 1.1: Storage Architecture Strategy

A Data Warehouse stores structured and processed data and is mainly designed for reporting and analytical queries. It provides consistent data models, but it is less flexible when dealing with large amounts of raw or unstructured data.

A Data Lake can store raw data in different formats, such as CSV, JSON, Parquet, and logs. It is flexible and scalable, but without proper organization and governance, it can become difficult to manage.

A Data Lakehouse combines ideas from both approaches. It provides the flexibility of a data lake while supporting structured data management and analytical workloads.

**Recommended Architecture**

I would recommend a Lakehouse-oriented architecture, with ClickHouse as the analytical serving database, PostgreSQL and SQL Server as operational sources, and object storage for raw historical data.

```mermaid
flowchart TD
    A["SQL Server ERP"] --> C["Data Ingestion"]
    B["PostgreSQL E-commerce"] --> C
    C --> D["Raw Data Storage<br/>Parquet / Object Storage"]
    D --> E["dbt Transformations"]
    E --> F["ClickHouse<br/>Analytical Database"]
    F --> G["Power BI / Tableau"]
    H["Apache Airflow"] -. "Orchestrates workflows" .-> C
    H -. "Schedules transformations" .-> E
```

**OLTP vs. OLAP**

- OLTP systems handle daily transactions, such as customer registration, orders, and payments. SQL Server and PostgreSQL are used for these operational workloads.
- OLAP systems are designed for analytical queries across large datasets. ClickHouse is suitable for this purpose because it is optimized for analytical workloads.

**Connecting BI Tools to Production PostgreSQL**

Connecting Power BI or Tableau directly to the production PostgreSQL database can affect application performance. Analytical queries may consume CPU, memory, and disk resources that are also needed by transactional operations.

I would move the required data into ClickHouse and connect BI tools to the analytical database instead. A read replica or CDC-based ingestion can also be considered when more frequent updates are needed.

---

### Task 1.2: Dimension & Fact Modeling

#### Task 1.2.1: Designing a Conformed Customer Dimension

I would create a shared customer dimension to combine customer information coming from the SQL Server ERP and the PostgreSQL e-commerce platform.

The main challenge is that the two systems may use different customer IDs for the same person. I would not assume that matching IDs represent the same customer.

To handle this, I would:

- Standardize customer information, especially email addresses and phone numbers.
- Use reliable identifiers to identify matching customers.
- Apply additional matching rules when exact matches are not available.
- Assign a warehouse surrogate key (`customer_key`) to each unique customer.
- Maintain a mapping between the original source IDs and the warehouse key.

**Example mapping:**

| Source System | Original ID | Customer Key |
|---|---|---|
| SQL Server | 105 | 1001 |
| PostgreSQL | 890 | 1001 |
| SQL Server | 106 | 1002 |

This allows both sales and web activity records to reference the same customer dimension.

```mermaid
flowchart TD
    A["SQL Server ERP<br/>customer_id = 105"] --> C["Customer Matching<br/>Deduplication & ID Mapping"]
    B["PostgreSQL<br/>user_id = 890"] --> C
    C --> D["dim_customers<br/>customer_key = 1001"]
    D --> E["fact_sales"]
    D --> F["fact_web_events"]
```

#### Task 1.2.2: Designing a Junk Dimension

I would create one junk dimension to store the three fields: `payment_method`, `delivery_type`, and `promotion_applied`.

These fields contain small sets of descriptive values and are useful for filtering and grouping sales data. Instead of keeping them as separate dimensions, combining them in one table keeps the fact table simpler and reduces unnecessary dimension tables.

**Proposed structure:**

| junk_dimension_key | payment_method | delivery_type | promotion_applied |
|---|---|---|---|
| 1 | Cash | Pickup | False |
| 2 | Credit | Standard | True |
| 3 | PayPal | Express | True |
| 4 | Cash | Standard | True |

Each unique combination receives its own surrogate key. The `fact_sales` table stores this key as a foreign key to the junk dimension.

```mermaid
erDiagram
    FACT_SALES }o--|| DIM_TRANSACTION_FLAGS : uses
    DIM_TRANSACTION_FLAGS {
        int junk_dimension_key PK
        string payment_method
        string delivery_type
        boolean promotion_applied
    }
    FACT_SALES {
        int sales_key PK
        int junk_dimension_key FK
        decimal sales_amount
    }
```

#### Task 1.2.3: Implementing SCD Type 2 and Type 3

**Shipping Address – SCD Type 2**

I would use SCD Type 2 for shipping addresses because the business needs to keep track of address changes over time, especially for historical sales and regional analysis.

Instead of overwriting the old address, I would insert a new record whenever the customer changes their shipping address.

The dimension would include:

- `customer_key`: Surrogate key for each version of the customer record.
- `customer_id`: Original customer identifier.
- `shipping_address`: Customer's shipping address.
- `region`: Region associated with the address.
- `valid_from`: Date the record became active.
- `valid_to`: Date the record stopped being active.
- `is_current`: Indicates whether this is the current record.

**Example SQL:**

```sql
UPDATE dim_customer
SET
    valid_to = CURRENT_DATE - INTERVAL '1 day',
    is_current = FALSE
WHERE customer_id = 105
  AND is_current = TRUE;

INSERT INTO dim_customer (
    customer_id,
    shipping_address,
    region,
    valid_from,
    valid_to,
    is_current
)
VALUES (
    105,
    'Cairo',
    'Greater Cairo',
    CURRENT_DATE,
    NULL,
    TRUE
);
```

This approach preserves the previous address and allows reports to use the address that was valid when each transaction occurred.

**Loyalty Tier – SCD Type 3**

For the loyalty tier, I would use SCD Type 3 because the requirement is to keep only the current and previous loyalty levels, rather than the complete history.

The dimension would contain two columns:

- `current_loyalty_tier`
- `previous_loyalty_tier`

Whenever the customer's tier changes, the current value is moved to the previous column, and the new value becomes the current one.

**Example:**

| customer_id | current_loyalty_tier | previous_loyalty_tier |
|---|---|---|
| 105 | Gold | Silver |
| 106 | Silver | Bronze |

```sql
UPDATE dim_customer
SET
    previous_loyalty_tier = current_loyalty_tier,
    current_loyalty_tier = 'Gold'
WHERE customer_id = 105;
```

This keeps the design simple while allowing the business to compare a customer's current loyalty tier with their previous one.


---

## Part 2: Data Pipelines & Performance Optimization

### Task 2.1: SSIS Lookup – Cache Modes

SSIS Lookup supports three cache modes:

| Cache Mode | Description | Main Consideration |
|---|---|---|
| Full Cache | Loads the entire reference dataset into memory before processing starts. | Fast lookups, but requires a large amount of memory. |
| Partial Cache | Loads lookup results into memory when they are needed and reuses cached results. | Balances memory usage and lookup performance. |
| No Cache | Does not store lookup results in memory. | Uses less memory, but may perform repeated database queries. |

**Recommended approach: Partial Cache**

For a product table containing 15 million rows, Full Cache may consume too much memory, especially when the available RAM is limited.

Since 95% of transactions involve the top 100 products, Partial Cache is a reasonable choice. Frequently requested products can remain in the cache, reducing repeated database lookups without loading the entire product table into memory.

I would also:

- Set an appropriate cache size based on available memory.
- Make sure the lookup key is indexed in the reference table.
- Monitor cache hits and misses to evaluate performance.

**Handling missing lookup products**

If a product is not found in the lookup table, I would redirect the unmatched rows to a separate error output instead of silently dropping them. These records can be logged and reviewed, then corrected or loaded later when the missing product information becomes available.

### Task 2.2: ClickHouse Partitioning and ORDER BY Strategy

For the `user_sessions` table, I would use monthly partitions based on the event timestamp and order the data by user ID and event time.

**Example table design:**

```sql
CREATE TABLE user_sessions
(
    session_id UInt64,
    user_id UInt64,
    event_time DateTime,
    event_type String,
    device_type String
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_time)
ORDER BY (user_id, event_time);
```

**Why this design?**

- `PARTITION BY toYYYYMM(event_time)`: Groups data by month, making it easier to manage historical data and filter queries by date ranges.
- `ORDER BY (user_id, event_time)`: Keeps each user's events ordered by time, which helps queries that analyze user activity and sessions over a specific period.

**Why avoid certain partitioning strategies?**

- **Partitioning by `user_id`:** This can create an extremely large number of partitions when the system has millions of users, increasing metadata and management overhead.
- **Partitioning by a timestamp with millisecond precision:** This may create too many small partitions, which negatively affects storage management and performance.
- **Too many partitions:** Increase metadata overhead and make background merge operations more expensive.

The partitioning strategy should use a relatively low-cardinality column, such as the event month, while the sorting key should reflect the most common query patterns.

I would also review actual query patterns before finalizing the `ORDER BY` key, since the best sorting order depends on how the data will be queried.



---

## Part 3: SQL & Linux Hands-on Mastery

### Task 3.1: SQL Logical Query Execution and LAG/LEAD

**1. Logical Query Execution Order**

The logical execution order of a typical SQL SELECT statement is:

1. `FROM` and `JOIN`
2. `WHERE`
3. `GROUP BY`
4. `HAVING`
5. `SELECT`
6. `DISTINCT`
7. `ORDER BY`
8. `LIMIT` / `OFFSET`

This order is different from the order in which SQL clauses are written. For example, `WHERE` filters rows before grouping, while `HAVING` filters groups after aggregation.

**2. Correcting the Query**

The original query has two main issues:

- `GROUP BY` is unnecessary because the query needs to keep individual web traffic records to calculate the previous and next pages.
- `HAVING COUNT(*) > 1` filters out records that do not belong to duplicate groups, which is not required.

There is also an important consideration with the date filter. If it is applied before calculating `LAG` and `LEAD`, visits before July 1, 2026 will not be available when finding the previous page.

**Corrected query:**

```sql
WITH TrafficWithNavigation AS (
    SELECT
        user_id,
        page_id,
        visit_time,

        LAG(page_id, 1) OVER (
            PARTITION BY user_id
            ORDER BY visit_time
        ) AS previous_page,

        LEAD(page_id, 1) OVER (
            PARTITION BY user_id
            ORDER BY visit_time
        ) AS next_page

    FROM web_traffic
)

SELECT
    user_id,
    page_id,
    visit_time,
    previous_page,
    next_page
FROM TrafficWithNavigation
WHERE visit_time >= '2026-07-01'
ORDER BY user_id, visit_time;
```

`PARTITION BY user_id` keeps each user's navigation history separate, while `ORDER BY visit_time` defines the sequence of visits.

### Task 3.2: De-duplication Using DML

**1. SQL query to remove duplicates**

Since the `raw_orders` table does not have a primary key, I would use PostgreSQL's system column `ctid` to identify individual rows.

```sql
WITH ranked_orders AS (
    SELECT
        ctid,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY load_timestamp ASC, ctid
        ) AS row_num
    FROM raw_orders
)
DELETE FROM raw_orders AS r
USING ranked_orders AS d
WHERE r.ctid = d.ctid
  AND d.row_num > 1;
```

**Explanation:**

- `PARTITION BY order_id` groups records belonging to the same order.
- `ORDER BY load_timestamp ASC` places the earliest loaded record first.
- `ROW_NUMBER()` assigns a number to each record within its group.
- The record with `row_num = 1` is kept, while all remaining records are deleted.
- `ctid` identifies the physical row in PostgreSQL, allowing us to delete specific records even without a primary key.

If two records have the same timestamp, `ctid` provides an additional tie-breaker.

**2. Handling 100 million rows**

A simple `DELETE ... WHERE ctid NOT IN (...)` approach can become inefficient on a table with 100 million rows for several reasons:

- It may require scanning and comparing a very large number of records.
- Sorting and duplicate detection can consume significant memory and cause disk spills.
- Deleting millions of rows generates substantial WAL and increases transaction overhead.
- Large delete operations can cause table bloat, requiring additional vacuuming.
- Long-running transactions and locking can affect other database operations.
- `NOT IN` also requires careful handling of NULL values.

**Alternative strategy: Create a deduplicated table**

For a very large table, I would consider creating a new table containing only the earliest record for each order using PostgreSQL's `DISTINCT ON`:

```sql
CREATE TABLE raw_orders_deduplicated AS
SELECT DISTINCT ON (order_id)
    order_id,
    customer_id,
    order_date,
    amount,
    load_timestamp
FROM raw_orders
ORDER BY order_id, load_timestamp ASC;
```

After creating the new table, I would:

1. Validate the record count and check for remaining duplicates.
2. Create the required indexes and constraints.
3. Coordinate incoming writes to avoid losing new records during migration.
4. Replace the original table with the deduplicated version after validation.

This approach avoids performing millions of individual row deletions and can be more efficient for large-scale deduplication, although it requires additional storage and a carefully planned table swap.

### Task 3.3: Linux Commands

**1. Finding and stopping the process using port 8080**

First, I would identify the process using the port:

```bash
sudo lsof -i :8080
```

This command displays the process details, including its PID.

Then, I would stop the process using its PID:

```bash
kill -9 <PID>
```

**2. Searching a 10GB log file**

To find occurrences of `OutOfMemoryError` and display five lines before and after each match, I would use:

```bash
grep -in -B 5 -A 5 "OutOfMemoryError" application.log
```

Explanation:

- `-i`: Makes the search case-insensitive.
- `-n`: Displays the line number.
- `-B 5`: Shows five lines before each match.
- `-A 5`: Shows five lines after each match.

`grep` processes the file incrementally instead of loading the entire 10GB file into memory, making it suitable for searching large log files.



---

## Part 4: Multi-Sheet Arabic Excel Data Pipeline

### 4.1 Project Overview

I built a Python-based ETL pipeline to extract, clean, transform, and validate data from an Excel workbook containing multiple worksheets with different structures.

The input workbook is:

`input/Sample_Input.xlsx`

The pipeline processes four worksheets and combines their data into one consistent, structured CSV file:

`output/Sample_Output.csv`

The main challenge was handling different sheet layouts while preserving the meaning of Arabic and English labels and producing a unified output format.

### 4.2 Pipeline Architecture

The pipeline follows these main stages:

```mermaid
flowchart TD
    A["Excel Workbooks"] --> B["Read Workbook Sheets"]
    B --> C["Arabic and English Text Cleaning"]
    C --> D["Sheet-Specific Transformations"]
    D --> E["Unified Data Structure"]
    E --> F["Data Validation"]
    F --> G["Sample_Output.csv"]
    H["Pipeline Logging"] -.-> B
    H -.-> F
```

The process is coordinated through `main.py`, which calls the reading, cleaning, transformation, and validation modules.

### 4.3 Project Structure

```text
Excel-Data-Extraction-Pipeline/
│
├── input/
│   └── Sample_Input.xlsx
│
├── output/
│   └── Sample_Output.csv
│
├── logs/
│   └── pipeline.log
│
├── src/
│   ├── main.py
│   ├── excel_reader.py
│   ├── arabic_cleaning.py
│   ├── transformations.py
│   └── validation.py
│
├── docs/
│   └── Technical_Assessment.md
│
├── requirements.txt
└── .gitignore
```

### 4.4 Implementation Details

**1. Excel Reading – `excel_reader.py`**

- Reads Excel workbooks and their worksheets.
- Handles worksheets with different layouts.
- Supports processing multiple workbooks sequentially through a workbook iterator.
- Keeps the input processing separate from transformation logic.

**2. Arabic and English Cleaning – `arabic_cleaning.py`**

- Normalizes Arabic text to make labels more consistent.
- Cleans unnecessary whitespace.
- Handles Arabic and English text in the same dataset.
- Preserves meaningful embedded line breaks instead of removing them.

**3. Data Transformations – `transformations.py`**

- Applies sheet-specific transformation rules.
- Converts different worksheet structures into a unified tabular format.
- Preserves the original Arabic labels and their English equivalents.
- Adds fields that describe the source sheet and the type of each record.
- Produces a consistent structure that can be used for reporting and analysis.

**4. Data Validation – `validation.py`**

The validation module checks data consistency and business rules after transformation.

It includes checks for education totals, establishment totals, and labour force consistency.

**5. Pipeline Orchestration – `main.py`**

The main script coordinates the pipeline stages:

1. Read the input workbooks.
2. Clean Arabic and English text.
3. Transform the worksheet data.
4. Run validation checks.
5. Export the final CSV output.
6. Record pipeline activity in the log file.

### 4.5 Output Data Structure

The final output contains 12 columns:

| Column | Description |
|---|---|
| `source_sheet` | Original worksheet name |
| `governorate` | Governorate name |
| `occupation` | Occupation information |
| `residence` | Residence category |
| `gender` | Gender category |
| `dimension` | Main data dimension |
| `category_ar` | Category label in Arabic |
| `category_en` | Category label in English |
| `sub_category_ar` | Subcategory label in Arabic |
| `sub_category_en` | Subcategory label in English |
| `value` | Numeric data value |
| `row_type` | Classification of the record |

The `row_type` column helps distinguish different record levels, such as:

- `Governorate`
- `Residence Total`
- `Occupation Group`
- `Republic Total`
- `Occupation Total`

This structure makes it easier to filter, aggregate, and analyze the data without having to work with the original worksheet layouts.

### 4.6 Data Validation and Results

I tested the pipeline using the provided sample workbook.

**Execution results:**

| Metric | Result |
|---|---:|
| Input worksheets processed | 4 |
| Total output records | 4,872 |
| Output columns | 12 |
| Duplicate output rows | 0 |
| Missing values in `value` | 0 |
| Negative values | 0 |
| Validation checks passed | 5 |

**Validation checks:**

| Validation | Records checked | Result |
|---|---:|---|
| Table 2 – Education totals | 228 | PASS |
| Table 18 – Education totals | 228 | PASS |
| Table 10 – Inside establishments | 90 | PASS |
| Table 10 – Outside establishments | 90 | PASS |
| Appendix – Labour force consistency | 81 | PASS |

All five validation checks passed successfully.

The pipeline also completed successfully in a separate Python virtual environment, confirming that the project dependencies and execution steps work outside the original development environment.

### 4.7 Handling Arabic Data and Missing Values

Arabic text requires careful normalization because visually similar characters and inconsistent spacing can affect grouping and matching.

The pipeline applies text normalization before using labels in transformation rules. It also preserves the original Arabic labels in the output alongside their English equivalents.

For placeholder values, the transformation logic supports handling common markers such as `-`, `.`, and `...`.

However, the provided input workbook did not contain these placeholders, so this behavior was not directly tested against the sample data.

### 4.8 Scalability and Future Improvements

The current implementation supports processing multiple workbooks sequentially and writing the results incrementally.

However, it currently loads all worksheets of one workbook into memory at a time. For hundreds of large workbooks, I would improve the pipeline in the following ways:

**1. Memory Optimization**

- Use `openpyxl` in read-only mode where appropriate.
- Process worksheet rows in smaller batches.
- Avoid keeping unnecessary intermediate DataFrames in memory.
- Write transformed records in batches.

**2. Processing and Performance**

- Profile execution time and memory usage to identify bottlenecks.
- Consider parallel processing for independent workbooks when resources allow.
- Use incremental processing to avoid reprocessing unchanged files.

**3. Reliability and Monitoring**

- Add structured logging with file-level execution status.
- Implement retry handling for temporary file or processing errors.
- Move invalid records to a separate error output for investigation.
- Track processed files to support safe reruns and avoid duplicate output.

**4. Production Orchestration**

For a production environment, Apache Airflow could schedule and monitor the workflow, while dbt could be used for downstream transformations if the data is loaded into a supported analytical database.

These are proposed improvements rather than features already implemented in the current pipeline.

### 4.9 Final Outcome

The project successfully transforms data from four differently structured Excel worksheets into a unified CSV dataset containing 4,872 records and 12 columns.

The implementation separates reading, cleaning, transformation, validation, and orchestration into dedicated modules. This makes the code easier to maintain, test, and extend.

The successful validation checks and execution in a separate environment provide confidence that the pipeline works correctly with the supplied sample data.

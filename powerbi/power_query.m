// power_query.m: Power Query (M) for the Order-to-Cash report. This file holds 9 separate queries.
// In Power BI Desktop: Home > Transform data > New Source > Blank Query > Advanced Editor,
// paste ONE block (from its "// ===== name =====" line down to the next banner), then rename the query
// to the name in the banner. Create FolderPath first (block 1). Every other query reads it.
// Types use the en-US culture so dates and decimals parse the same on any machine.
// Empty CSV cells become null (numbers and dates stay blank, they never turn into errors).


// ===== FolderPath =====  (Home > Manage Parameters > New Parameter: Name FolderPath, Type Text, Current Value below)
// Replace C:\path\to\powerbi\data\ with the full path of your powerbi\data folder (keep the final backslash):
"C:\path\to\powerbi\data\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


// ===== dim_customer =====
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\dim_customer.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"customer_id", type text}, {"customer_name", type text}, {"segment", type text}, {"region", type text},
        {"terms_days", Int64.Type}, {"payment_run", type text}, {"credit_limit", type number}}, "en-US")
in
    Typed


// ===== dim_date =====  (mark as date table on date_key after loading; see build_guide.md)
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\dim_date.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"date_key", type date}, {"year", Int64.Type}, {"month", Int64.Type},
        {"weekday_num", Int64.Type}, {"is_working_day", Int64.Type}}, "en-US")
in
    Typed


// ===== fact_order =====  (one row per order; five stage durations in calendar days)
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\fact_order.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"order_id", type text}, {"customer_id", type text},
        {"order_ts", type datetime}, {"order_date", type date}, {"order_value", type number},
        {"credit_missing", Int64.Type}, {"entry_flag", Int64.Type}, {"is_duplicate", Int64.Type},
        {"first_decision_ts", type datetime}, {"approved_ts", type datetime}, {"is_rejected", Int64.Type},
        {"shipped_ts", type datetime}, {"invoice_ts", type datetime}, {"due_ts", type datetime}, {"paid_ts", type datetime},
        {"invoice_corrected", Int64.Type}, {"has_later_exception", Int64.Type}, {"sla_deadline_ts", type datetime},
        {"rule_eligible", Int64.Type}, {"is_paid", Int64.Type},
        {"approval_days", type number}, {"fulfilment_days", type number}, {"invoicing_days", type number},
        {"terms_days", type number}, {"late_days", type number}, {"o2c_days", type number},
        {"auto_approved", Int64.Type}}, "en-US")
in
    Typed


// ===== fact_invoice =====  (days_past_due_asof is filled only for open invoices; paid_on_time only for paid ones)
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\fact_invoice.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"invoice_id", type text}, {"order_id", type text}, {"customer_id", type text},
        {"invoice_ts", type datetime}, {"due_ts", type datetime}, {"terms_days", Int64.Type},
        {"amount", type number}, {"original_amount", type number}, {"corrected", Int64.Type},
        {"paid_ts", type datetime}, {"paid_amount", type number}, {"is_open", Int64.Type},
        {"days_past_due_asof", type number}, {"paid_on_time", type number}}, "en-US")
in
    Typed


// ===== fact_payment =====
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\fact_payment.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"payment_id", type text}, {"invoice_id", type text}, {"order_id", type text},
        {"payment_ts", type datetime}, {"amount", type number}, {"payment_run", type text},
        {"days_late", type number}}, "en-US")
in
    Typed


// ===== scenario_results =====  (one row per seed and scenario; the AS-IS rows have no TO-BE values and are dropped)
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\scenario_results.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"seed", Int64.Type}, {"scenario", type text}, {"n_pop", Int64.Type},
        {"o2c_asis", type number}, {"o2c_tobe", type number}, {"h1_days_saved", type number},
        {"auto_share", type number}, {"h3_rate", type number},
        {"n_auto", Int64.Type}, {"n_auto_later_exc", Int64.Type}, {"tobe_kpi05", type number},
        {"asis_approval", type number}, {"asis_fulfilment", type number},
        {"asis_invoicing", type number}, {"asis_late", type number}}, "en-US"),
    TobeOnly = Table.SelectRows(Typed, each [scenario] <> "asis"),
    WithOrder = Table.AddColumn(TobeOnly, "ScenarioOrder", each if [scenario] = "low" then 1 else if [scenario] = "medium" then 2 else 3, Int64.Type)  // sort key: low, medium, high
in
    WithOrder


// ===== real_compare =====  (page 3 table: average days, my model against real City of Los Angeles invoices)
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\real_compare.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"step", type text}, {"step_order", Int64.Type}, {"my_model", type number}, {"los_angeles", type number}}, "en-US")
in
    Typed


// ===== real_facts =====  (page 3 charts and text: one row per number from the real-data check; chart groups the rows)
let
    Source = Csv.Document(File.Contents(Text.TrimEnd(FolderPath, "\") & "\real_facts.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"chart", type text}, {"label", type text}, {"value", type number}, {"label_order", Int64.Type}}, "en-US")
in
    Typed

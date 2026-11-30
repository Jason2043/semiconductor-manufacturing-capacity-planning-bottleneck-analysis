// Create a blank query named LoadProjectCsv and paste this function.
// Create a TEXT parameter named OutputFolder, e.g. C:\Projects\Semiconductor\outputs
// Keep filenames as supplied; output CSVs use UTF-8 and decimal dots.
(FileName as text, Types as list) as table =>
let
    Raw = Csv.Document(File.Contents(OutputFolder & "/" & FileName),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars=true]),
    Blanks = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Blanks, Types, "en-US")
in
    Typed

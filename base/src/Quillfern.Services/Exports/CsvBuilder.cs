using System.Text;

namespace Quillfern.Services.Exports;

/// <summary>Builds the text of a CSV export, see docs/exports.md.</summary>
public sealed class CsvBuilder
{
    private readonly StringBuilder _text = new();

    public CsvBuilder(params string[] header) => Row(header);

    public CsvBuilder Row(params object?[] fields)
    {
        _text.AppendJoin(',', fields.Select(Format)).Append('\n');
        return this;
    }

    public override string ToString() => _text.ToString();

    private static string Format(object? value) => value switch
    {
        null => "",
        DateTime moment => moment.ToString("yyyy-MM-dd HH:mm"),
        DateOnly day => day.ToString("yyyy-MM-dd"),
        decimal number => number.ToString("0.00"),
        _ => value.ToString() ?? ""
    };
}

using Microsoft.EntityFrameworkCore.Storage.ValueConversion;

namespace Quillfern.Services.Data;

/// <summary>SQLite does not keep the kind of a date: everything written and read is UTC.</summary>
public sealed class UtcDateTimeConverter() : ValueConverter<DateTime, DateTime>(
    value => value.Kind == DateTimeKind.Local ? value.ToUniversalTime() : value,
    value => DateTime.SpecifyKind(value, DateTimeKind.Utc));

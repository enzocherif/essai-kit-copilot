using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Caching.Memory;
using Quillfern.Services.Data;

namespace Quillfern.Services.Catalogue;

/// <summary>The home screen asks for the categories all the time: they are kept until the catalogue changes.</summary>
public sealed class CategoryCache(QuillfernDbContext db, IMemoryCache cache)
{
    private const string Key = "catalogue.categories";

    public async Task<IReadOnlyList<CategoryDto>> GetAsync(CancellationToken cancellationToken)
    {
        if (cache.TryGetValue(Key, out IReadOnlyList<CategoryDto>? known) && known is not null)
        {
            return known;
        }

        var categories = await db.Equipment
            .GroupBy(e => e.Category)
            .Select(g => new { Name = g.Key, Count = g.Count() })
            .OrderBy(c => c.Name)
            .ToListAsync(cancellationToken);
        IReadOnlyList<CategoryDto> result = categories.Select(c => new CategoryDto(c.Name, c.Count)).ToList();
        cache.Set(Key, result, TimeSpan.FromMinutes(10));
        return result;
    }

    public void Invalidate() => cache.Remove(Key);
}

using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Entities;
using Quillfern.Domain.Exceptions;
using Quillfern.Domain.Staff;
using Quillfern.Services.Audit;
using Quillfern.Services.Data;

namespace Quillfern.Services.Catalogue;

public interface IEquipmentService
{
    Task<PageDto<EquipmentDto>> SearchAsync(string? depot, string? category, string? text, int page, int pageSize, CancellationToken cancellationToken);
    Task<EquipmentDto> GetAsync(int id, CancellationToken cancellationToken);
    Task<IReadOnlyList<CategoryDto>> GetCategoriesAsync(CancellationToken cancellationToken);
    Task<EquipmentDto> CreateAsync(CreateEquipmentRequest request, StaffMember staff, CancellationToken cancellationToken);
}

public sealed class EquipmentService(QuillfernDbContext db, CategoryCache categories, IAuditLog audit) : IEquipmentService
{
    public async Task<PageDto<EquipmentDto>> SearchAsync(
        string? depot, string? category, string? text, int page, int pageSize, CancellationToken cancellationToken)
    {
        if (page < 1 || pageSize is < 1 or > 100)
        {
            throw new InvalidRequestException("The page starts at 1 and holds 1 to 100 items.");
        }

        var query = db.Equipment.AsNoTracking();
        if (!string.IsNullOrWhiteSpace(depot))
        {
            query = query.Where(e => e.Depot.Code == depot);
        }

        if (!string.IsNullOrWhiteSpace(category))
        {
            query = query.Where(e => e.Category == category);
        }

        if (!string.IsNullOrWhiteSpace(text))
        {
            query = query.Where(e => EF.Functions.Like(e.Name, $"%{text}%"));
        }

        var total = await query.CountAsync(cancellationToken);
        var items = await query
            .Include(e => e.Depot)
            .OrderBy(e => e.Name).ThenBy(e => e.Id)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        return new PageDto<EquipmentDto>(items.Select(ToDto).ToList(), page, pageSize, total);
    }

    public async Task<EquipmentDto> GetAsync(int id, CancellationToken cancellationToken)
    {
        var equipment = await db.Equipment.AsNoTracking().Include(e => e.Depot)
            .SingleOrDefaultAsync(e => e.Id == id, cancellationToken)
            ?? throw new NotFoundException("Equipment", id);
        return ToDto(equipment);
    }

    public Task<IReadOnlyList<CategoryDto>> GetCategoriesAsync(CancellationToken cancellationToken) =>
        categories.GetAsync(cancellationToken);

    public async Task<EquipmentDto> CreateAsync(CreateEquipmentRequest request, StaffMember staff, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(request.Sku) || string.IsNullOrWhiteSpace(request.Name) || string.IsNullOrWhiteSpace(request.Category))
        {
            throw new InvalidRequestException("Sku, name and category are required.");
        }

        if (request.DailyRate <= 0 || request.UnitsOwned < 0)
        {
            throw new InvalidRequestException("The daily rate must be positive and the number of units cannot be negative.");
        }

        var depot = await db.Depots.SingleOrDefaultAsync(d => d.Code == request.Depot, cancellationToken)
            ?? throw new NotFoundException("Depot", request.Depot);
        EnsureMayEdit(staff, depot);

        if (await db.Equipment.AnyAsync(e => e.Sku == request.Sku, cancellationToken))
        {
            throw new ConflictException($"Sku {request.Sku} is already used.");
        }

        var equipment = new Equipment
        {
            Sku = request.Sku,
            Name = request.Name,
            Category = request.Category,
            Depot = depot,
            DailyRate = request.DailyRate,
            UnitsOwned = request.UnitsOwned
        };
        db.Equipment.Add(equipment);
        audit.Record(staff, "equipment.created", equipment.Sku);
        await db.SaveChangesAsync(cancellationToken);
        categories.Invalidate();
        return ToDto(equipment);
    }

    private static void EnsureMayEdit(StaffMember staff, Depot depot)
    {
        if (staff.Role == StaffRole.Clerk || !staff.WorksAt(depot.Code))
        {
            throw new AccessDeniedException($"Only a manager of {depot.Code} may change its equipment.");
        }
    }

    private static EquipmentDto ToDto(Equipment e) =>
        new(e.Id, e.Sku, e.Name, e.Category, e.Depot.Code, e.DailyRate, e.Depot.Currency, e.UnitsOwned);
}

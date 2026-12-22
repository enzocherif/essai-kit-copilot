using Quillfern.Domain.Entities;
using Quillfern.Domain.Staff;
using Quillfern.Services.Data;

namespace Quillfern.Services.Audit;

public interface IAuditLog
{
    /// <summary>Adds an entry to the current unit of work; it is stored by the next save.</summary>
    void Record(StaffMember staff, string action, string subject);
}

public sealed class AuditLog(QuillfernDbContext db, TimeProvider time) : IAuditLog
{
    public void Record(StaffMember staff, string action, string subject) =>
        db.AuditEntries.Add(new AuditEntry
        {
            Actor = staff.Id,
            Action = action,
            Subject = subject,
            AtUtc = time.GetUtcNow().UtcDateTime
        });
}

using Quillfern.Domain.Staff;

namespace Quillfern.Services.Rentals;

public interface IRentalService
{
    Task<IReadOnlyList<RentalDto>> ListAsync(StaffMember staff, CancellationToken cancellationToken);
    Task<RentalDto> GetAsync(int id, StaffMember staff, CancellationToken cancellationToken);
    Task<RentalDto> BookAsync(BookRentalRequest request, StaffMember staff, CancellationToken cancellationToken);
    Task<RentalDto> PickUpAsync(int id, StaffMember staff, CancellationToken cancellationToken);
    Task<RentalDto> ReturnAsync(int id, StaffMember staff, CancellationToken cancellationToken);
    Task<RentalDto> CancelAsync(int id, StaffMember staff, CancellationToken cancellationToken);
}

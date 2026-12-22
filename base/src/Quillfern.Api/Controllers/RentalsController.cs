using Microsoft.AspNetCore.Mvc;
using Quillfern.Api.Auth;
using Quillfern.Services.Billing;
using Quillfern.Services.Rentals;

namespace Quillfern.Api.Controllers;

[ApiController]
[Route("api/rentals")]
public sealed class RentalsController(IRentalService rentals, IInvoiceService invoices) : ControllerBase
{
    [HttpGet]
    public Task<IReadOnlyList<RentalDto>> List(CancellationToken cancellationToken) =>
        rentals.ListAsync(User.ToStaff(), cancellationToken);

    [HttpGet("{id:int}")]
    public Task<RentalDto> Get(int id, CancellationToken cancellationToken) =>
        rentals.GetAsync(id, User.ToStaff(), cancellationToken);

    [HttpPost]
    public async Task<ActionResult<RentalDto>> Book(BookRentalRequest request, CancellationToken cancellationToken)
    {
        var rental = await rentals.BookAsync(request, User.ToStaff(), cancellationToken);
        return CreatedAtAction(nameof(Get), new { id = rental.Id }, rental);
    }

    [HttpPost("{id:int}/pickup")]
    public Task<RentalDto> PickUp(int id, CancellationToken cancellationToken) =>
        rentals.PickUpAsync(id, User.ToStaff(), cancellationToken);

    [HttpPost("{id:int}/return")]
    public Task<RentalDto> Return(int id, CancellationToken cancellationToken) =>
        rentals.ReturnAsync(id, User.ToStaff(), cancellationToken);

    [HttpPost("{id:int}/cancel")]
    public Task<RentalDto> Cancel(int id, CancellationToken cancellationToken) =>
        rentals.CancelAsync(id, User.ToStaff(), cancellationToken);

    [HttpPost("{id:int}/invoice")]
    public async Task<ActionResult<InvoiceDto>> Invoice(int id, CancellationToken cancellationToken)
    {
        var invoice = await invoices.IssueAsync(id, User.ToStaff(), cancellationToken);
        return CreatedAtAction(nameof(InvoicesController.Get), "Invoices", new { id = invoice.Id }, invoice);
    }
}

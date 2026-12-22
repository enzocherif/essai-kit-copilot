using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Quillfern.Api.Auth;
using Quillfern.Services.Billing;
using Quillfern.Services.Exports;

namespace Quillfern.Api.Controllers;

[ApiController]
[Route("api/invoices")]
public sealed class InvoicesController(IInvoiceService invoices, IInvoiceExportService exports) : ControllerBase
{
    [HttpGet("{id:int}")]
    public Task<InvoiceDto> Get(int id, CancellationToken cancellationToken) =>
        invoices.GetAsync(id, User.ToStaff(), cancellationToken);

    [HttpGet("export.csv")]
    [Authorize(Policies.BackOffice)]
    public async Task<IActionResult> Export([FromQuery] DateOnly from, [FromQuery] DateOnly to, CancellationToken cancellationToken) =>
        Content(await exports.ExportAsync(from, to, cancellationToken), "text/csv");
}

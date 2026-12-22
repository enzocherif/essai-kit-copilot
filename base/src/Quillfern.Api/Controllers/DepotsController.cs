using Microsoft.AspNetCore.Mvc;
using Quillfern.Api.Auth;
using Quillfern.Services.Catalogue;
using Quillfern.Services.Exports;

namespace Quillfern.Api.Controllers;

[ApiController]
[Route("api/depots")]
public sealed class DepotsController(IDepotService depots, IClosingReportService reports) : ControllerBase
{
    [HttpGet]
    public Task<IReadOnlyList<DepotDto>> List(CancellationToken cancellationToken) => depots.GetAllAsync(cancellationToken);

    [HttpGet("{code}")]
    public Task<DepotDto> Get(string code, CancellationToken cancellationToken) => depots.GetAsync(code, cancellationToken);

    [HttpGet("{code}/closing-report")]
    public Task<ClosingReportDto> ClosingReport(string code, [FromQuery] DateOnly date, CancellationToken cancellationToken) =>
        reports.GetAsync(code, date, User.ToStaff(), cancellationToken);

    [HttpGet("{code}/closing-report.csv")]
    public async Task<IActionResult> ClosingReportCsv(string code, [FromQuery] DateOnly date, CancellationToken cancellationToken) =>
        Content(await reports.GetCsvAsync(code, date, User.ToStaff(), cancellationToken), "text/csv");
}

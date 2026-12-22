using Microsoft.AspNetCore.Mvc;
using Quillfern.Services.Billing;

namespace Quillfern.Api.Controllers;

[ApiController]
[Route("api/quotes")]
public sealed class QuotesController(IQuoteService quotes) : ControllerBase
{
    [HttpPost]
    public Task<QuoteDto> Quote(QuoteRequest request, CancellationToken cancellationToken) =>
        quotes.QuoteAsync(request, cancellationToken);
}

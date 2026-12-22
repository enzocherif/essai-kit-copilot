using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Quillfern.Api.Auth;
using Quillfern.Services.Billing;
using Quillfern.Services.Customers;

namespace Quillfern.Api.Controllers;

[ApiController]
[Route("api/customers")]
public sealed class CustomersController(ICustomerService customers, IStatementService statements) : ControllerBase
{
    [HttpGet("{id:int}")]
    [Authorize(Policies.BackOffice)]
    public Task<CustomerDto> Get(int id, CancellationToken cancellationToken) => customers.GetAsync(id, cancellationToken);

    [HttpPost]
    public async Task<ActionResult<CustomerDto>> Create(SaveCustomerRequest request, CancellationToken cancellationToken)
    {
        var created = await customers.CreateAsync(request, cancellationToken);
        return CreatedAtAction(nameof(Get), new { id = created.Id }, created);
    }

    [HttpPut("{id:int}")]
    [Authorize(Policies.BackOffice)]
    public Task<CustomerDto> Update(int id, SaveCustomerRequest request, CancellationToken cancellationToken) =>
        customers.UpdateAsync(id, request, cancellationToken);

    [HttpGet("{id:int}/statement")]
    [Authorize(Policies.BackOffice)]
    public Task<StatementDto> Statement(int id, [FromQuery] string month, CancellationToken cancellationToken) =>
        statements.GetAsync(id, month, cancellationToken);
}

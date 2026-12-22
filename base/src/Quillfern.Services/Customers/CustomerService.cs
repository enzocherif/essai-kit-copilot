using Quillfern.Domain.Entities;
using Quillfern.Domain.Exceptions;
using Quillfern.Services.Data;

namespace Quillfern.Services.Customers;

public sealed record CustomerDto(int Id, string Name, string Email, string? Phone);

public sealed record SaveCustomerRequest(string Name, string Email, string? Phone = null);

public interface ICustomerService
{
    Task<CustomerDto> GetAsync(int id, CancellationToken cancellationToken);
    Task<CustomerDto> CreateAsync(SaveCustomerRequest request, CancellationToken cancellationToken);
    Task<CustomerDto> UpdateAsync(int id, SaveCustomerRequest request, CancellationToken cancellationToken);
}

public sealed class CustomerService(QuillfernDbContext db) : ICustomerService
{
    public async Task<CustomerDto> GetAsync(int id, CancellationToken cancellationToken) =>
        ToDto(await FindAsync(id, cancellationToken));

    public async Task<CustomerDto> CreateAsync(SaveCustomerRequest request, CancellationToken cancellationToken)
    {
        Validate(request);
        var customer = new Customer { Name = request.Name, Email = request.Email, Phone = request.Phone };
        db.Customers.Add(customer);
        await db.SaveChangesAsync(cancellationToken);
        return ToDto(customer);
    }

    public async Task<CustomerDto> UpdateAsync(int id, SaveCustomerRequest request, CancellationToken cancellationToken)
    {
        Validate(request);
        var customer = await FindAsync(id, cancellationToken);
        customer.Name = request.Name;
        customer.Email = request.Email;
        customer.Phone = request.Phone;
        await db.SaveChangesAsync(cancellationToken);
        return ToDto(customer);
    }

    private async Task<Customer> FindAsync(int id, CancellationToken cancellationToken) =>
        await db.Customers.FindAsync([id], cancellationToken) ?? throw new NotFoundException("Customer", id);

    private static void Validate(SaveCustomerRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.Name) || string.IsNullOrWhiteSpace(request.Email))
        {
            throw new InvalidRequestException("Name and e-mail are required.");
        }
    }

    private static CustomerDto ToDto(Customer c) => new(c.Id, c.Name, c.Email, c.Phone);
}

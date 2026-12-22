namespace Quillfern.Domain.Exceptions;

/// <summary>An operation refused for a reason the caller can understand.</summary>
public abstract class DomainException(string message) : Exception(message);

public sealed class InvalidRequestException(string message) : DomainException(message);

public sealed class NotFoundException(string what, object id) : DomainException($"{what} {id} does not exist.");

public sealed class ConflictException(string message) : DomainException(message);

public sealed class AccessDeniedException(string message) : DomainException(message);

public sealed class DepositDeclinedException(string message) : DomainException(message);

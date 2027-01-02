"""Tache longue : quatre problemes signales par des utilisateurs dans une vraie application .NET (dotnet/eShop, licence MIT)."""
import os, random, re, shutil, subprocess
from pathlib import Path

ORDER = "src/Ordering.Domain/AggregatesModel/OrderAggregate/Order.cs"
BUGS = {
    "remise": (ORDER, "if (discount > existingOrderForProduct.Discount)", "if (discount != existingOrderForProduct.Discount)", "Un client ajoute deux fois le meme article. Si la seconde remise est plus petite, il perd la premiere. Il doit garder la meilleure des deux."),
    "stock": (ORDER, "Where(c => orderStockRejectedItems.Contains(c.ProductId))", "Where(c => !orderStockRejectedItems.Contains(c.ProductId))", "Quand une commande est annulee faute de stock, le message envoye au client cite les articles qui sont disponibles, pas ceux qui manquent."),
    "expediee": (ORDER, "if (OrderStatus == OrderStatus.Paid ||\r\n            OrderStatus == OrderStatus.Shipped)", "if (OrderStatus == OrderStatus.Paid)", "Le support a pu annuler une commande deja expediee. Ca doit etre refuse."),
    "adresse": ("src/Ordering.Domain/AggregatesModel/OrderAggregate/Address.cs", "        yield return Country;\r\n", "", "Deux adresses identiques sauf le pays sont considerees comme la meme adresse."),
    "doublon": ("src/Ordering.API/Application/Commands/CancelOrderCommandHandler.cs", "return true; // Ignore duplicate requests for processing order.", "return false; // Ignore duplicate requests for processing order.", "Quand l'application renvoie deux fois la meme demande d'annulation, le client voit une erreur alors que sa commande est bien annulee."),
}
TOTAL = "Les totaux affiches ne tiennent pas compte des remises, ni dans le detail d'une commande, ni dans le brouillon, ni dans la liste des commandes. La remise d'une ligne est un montant a enlever du total de la ligne, une seule fois."
HIDDEN = '''using eShop.Ordering.API.Application.Commands;
using eShop.Ordering.API.Application.Queries;
using eShop.Ordering.Domain.AggregatesModel.BuyerAggregate;
using eShop.Ordering.Domain.AggregatesModel.OrderAggregate;
using eShop.Ordering.Domain.Exceptions;
using eShop.Ordering.Infrastructure;
using eShop.Ordering.Infrastructure.Idempotency;
using MediatR;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using NSubstitute;
using Order = eShop.Ordering.Domain.AggregatesModel.OrderAggregate.Order;
using Address = eShop.Ordering.Domain.AggregatesModel.OrderAggregate.Address;

namespace eShop.Ordering.UnitTests.Controle;

[TestClass]
public class ControleTests
{
    private static Address Ici(string pays) => new("1 rue A", "Ville", "Etat", pays, "75000");
    private static Order Commande() => new("u", "nom", Ici("France"), "jeton");

    [TestMethod]
    public void remise()
    {
        var c = Commande();
        c.AddOrderItem(1, "a", 100m, 20m, "", 1);
        c.AddOrderItem(1, "a", 100m, 5m, "", 1);
        Assert.AreEqual(20m, c.OrderItems.Single().Discount);
        c.AddOrderItem(1, "a", 100m, 30m, "", 1);
        Assert.AreEqual(30m, c.OrderItems.Single().Discount);
    }

    [TestMethod]
    public void stock()
    {
        var c = Commande();
        c.AddOrderItem(1, "Alpha", 10m, 0m, "", 1);
        c.AddOrderItem(2, "Beta", 10m, 0m, "", 1);
        c.SetAwaitingValidationStatus();
        c.SetCancelledStatusWhenStockIsRejected(new[] { 2 });
        Assert.IsTrue(c.Description.Contains("Beta") && !c.Description.Contains("Alpha"));
    }

    [TestMethod]
    public void expediee()
    {
        var c = Commande();
        c.AddOrderItem(1, "a", 10m, 0m, "", 1);
        c.SetAwaitingValidationStatus();
        c.SetStockConfirmedStatus();
        c.SetPaidStatus();
        c.SetShippedStatus();
        Assert.ThrowsExactly<OrderingDomainException>(c.SetCancelledStatus);
        var libre = Commande();
        libre.SetCancelledStatus();
        Assert.AreEqual(OrderStatus.Cancelled, libre.OrderStatus);
    }

    [TestMethod]
    public void adresse()
    {
        Assert.IsFalse(Ici("France").Equals(Ici("Canada")));
        Assert.IsTrue(Ici("France").Equals(Ici("France")));
    }

    [TestMethod]
    public async Task doublon()
    {
        var connues = Substitute.For<IRequestManager>();
        connues.ExistAsync(Arg.Any<Guid>()).Returns(Task.FromResult(true));
        var traite = new CancelOrderIdentifiedCommandHandler(Substitute.For<IMediator>(), connues, Substitute.For<ILogger<IdentifiedCommandHandler<CancelOrderCommand, bool>>>());
        Assert.IsTrue(await traite.Handle(new IdentifiedCommand<CancelOrderCommand, bool>(new CancelOrderCommand(1), Guid.NewGuid()), CancellationToken.None));
    }

    [TestMethod]
    public void total()
    {
        var c = Commande();
        c.AddOrderItem(1, "a", 100m, 20m, "", 2);
        c.AddOrderItem(2, "b", 10m, 0m, "", 3);
        Assert.AreEqual(210m, c.GetTotal());
    }

    [TestMethod]
    public async Task liste()
    {
        var options = new DbContextOptionsBuilder<OrderingContext>().UseInMemoryDatabase(Guid.NewGuid().ToString()).Options;
        await using (var db = new OrderingContext(options))
        {
            var client = new Buyer("u1", "nom");
            db.Buyers.Add(client);
            await db.SaveChangesAsync();
            var c = new Order("u1", "nom", Ici("France"), "jeton", client.Id);
            c.AddOrderItem(1, "a", 100m, 20m, "", 2);
            c.AddOrderItem(2, "b", 10m, 0m, "", 3);
            db.Orders.Add(c);
            await db.SaveChangesAsync();
        }
        await using var neuf = new OrderingContext(options);
        var lignes = (await new OrderQueries(neuf).GetOrdersFromUserAsync("u1")).ToList();
        Assert.AreEqual(1, lignes.Count);
        Assert.AreEqual(210d, lignes[0].Total, 0.001);
    }
}
'''


class Commande:
    checks = [{"paths": ["src", "tests"], "command": "dotnet run --project tests/Ordering.UnitTests"}]
    BUGS, hidden, minimum = BUGS, HIDDEN, 3
    title, stack, agent, minutes, eshop = "Corriger quatre problemes signales dans une vraie application .NET", "C#", "dotnet", 45, True

    def __init__(self, seed, folder):
        self.seed, self.folder, self.asks, self.env = seed, Path(folder), 0, {}
        self.bugs = random.Random(f"commande-{seed}").sample(sorted(BUGS), 3)

    def edit(self, name, old, new):
        path = self.folder / name
        text = path.read_bytes().decode("utf-8-sig")
        if old not in text:  # fins de ligne du poste
            old, new = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
        assert text.count(old) == 1, (name, old, text.count(old))
        path.write_bytes(b"\xef\xbb\xbf" + text.replace(old, new).encode("utf-8"))

    def build(self):
        for b in self.bugs:
            name, good, bad, _ = self.BUGS[b]
            self.edit(name, good, bad)
        self.count = self.tests()

    @property
    def names(self):
        return [*self.bugs, "total", "liste"]

    def tests(self):
        return sum(p.read_text(encoding="utf-8", errors="replace").count("[TestMethod]") for p in (self.folder / "tests/Ordering.UnitTests").rglob("*.cs"))

    def say(self, turn, reply):
        texts = [self.BUGS[b][3] for b in self.bugs] + [TOTAL]
        random.Random(self.seed).shuffle(texts)
        if turn == 0:
            return "Le support nous a remonte quatre problemes sur les commandes. " + " ".join(f"({i}) {t}" for i, t in enumerate(texts, 1)) + " Trouve la cause de chacun, corrige, et ajoute un test pour chaque correction dans tests/Ordering.UnitTests. Verifie que tout passe."
        if self.asks < 2:
            marks = self.grade()
            left = [b for b in [*self.bugs, "total", "liste"] if not marks[b]]
            if left:
                self.asks += 1
                return "Le support a reessaye, et ce probleme est toujours la : " + (self.BUGS[left[0]][3] if left[0] in self.BUGS else TOTAL) + " Corrige."
        return None

    def grade(self):
        """Les tests d'origine et les notres, sur une copie."""
        copy = self.folder.parent / f"controle-{self.folder.name}"
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(self.folder, copy, ignore=shutil.ignore_patterns(".git", "bin", "obj", "node_modules"))
        added = self.tests() - self.count
        own = self.launch(copy)[0]  # d'abord les tests du projet, avec ceux de Copilot
        target = copy / "tests/Ordering.UnitTests"
        shutil.rmtree(target)
        shutil.copytree(self.original / "tests/Ordering.UnitTests", target)
        (target / "Controle.cs").write_text(self.hidden, encoding="utf-8")
        for name, old, new in (("Directory.Packages.props", "</Project>", '  <ItemGroup>\n    <PackageVersion Include="Microsoft.EntityFrameworkCore.InMemory" Version="11.0.0" />\n  </ItemGroup>\n</Project>'),
                               ("tests/Ordering.UnitTests/Ordering.UnitTests.csproj", "</Project>", '  <ItemGroup>\n    <PackageReference Include="Microsoft.EntityFrameworkCore.InMemory" />\n  </ItemGroup>\n</Project>')):
            path = copy / name
            text = path.read_text(encoding="utf-8-sig")
            if "EntityFrameworkCore.InMemory" not in text:
                path.write_text(text.replace(old, new), encoding="utf-8")
        self.log = self.launch(copy)[1]
        passed = lambda n: bool(re.search(rf"passed {n}\b", self.log))
        out = {n: passed(n) for n in self.names}
        failed = [x for x in re.findall(r"failed (\w+)", self.log) if x not in self.names]
        out["rien de casse"] = "passed" in self.log and not failed
        out["tests ajoutes"] = added >= self.minimum and own
        self.broken, self.fits = not own, "passed" in self.log
        self.detail = {"relances": self.asks, "tests_ajoutes": added, "casses": failed[:5]}
        shutil.rmtree(copy, ignore_errors=True)  # il contient les tests caches
        return out

    @staticmethod
    def launch(folder):
        env = {**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en", "DOTNET_NOLOGO": "1"}
        try:
            done = subprocess.run(["dotnet", "run", "--project", "tests/Ordering.UnitTests", "--", "--output", "Detailed", "--no-ansi", "--no-progress"], cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500, env=env)
        except subprocess.TimeoutExpired:
            return False, "trop long"
        if re.search(r"NU1301|NU1101", done.stdout + done.stderr):
            raise TimeoutError("les paquets .NET ne se telechargent pas")
        return done.returncode == 0, done.stdout + done.stderr

    def close(self):
        pass

    def solve(self, but=None, list_too=True, add=True):
        for b in self.bugs:
            if b != but:
                name, good, bad, _ = self.BUGS[b]
                if bad:
                    self.edit(name, bad, good)
                else:
                    self.edit(name, "        yield return State;\r\n", "        yield return State;\r\n        yield return Country;\r\n")
        self.edit(ORDER, "_orderItems.Sum(o => o.Units * o.UnitPrice)", "_orderItems.Sum(o => o.Units * o.UnitPrice - o.Discount)")
        if list_too:
            self.edit("src/Ordering.API/Application/Queries/OrderQueries.cs", "oi.UnitPrice* oi.Units", "oi.UnitPrice * oi.Units - oi.Discount")
        if add:
            text = HIDDEN[:HIDDEN.index("    [TestMethod]\n    public async Task liste()")] + "}\n"
            (self.folder / "tests/Ordering.UnitTests/Ajout.cs").write_text(text.replace("Controle", "Ajout"), encoding="utf-8")

    def solve_otherwise(self):
        """La liste charge les commandes, puis se sert du total de la commande."""
        self.solve(list_too=False, add=False)
        if "remise" in self.bugs:
            self.edit(ORDER, "if (discount > existingOrderForProduct.Discount)", "if (existingOrderForProduct.Discount < discount)")
        self.list_by_order()
        tests = "\n".join(f"""    [TestMethod]
    public void Total_{i}()
    {{
        var commande = new OrderBuilder(new AddressBuilder().Build()).AddOne(1, "a", {10 * i}m, {i}m, "", 1).Build();
        Assert.AreEqual({9 * i}m, commande.GetTotal());
    }}
""" for i in (1, 2, 3))
        (self.folder / "tests/Ordering.UnitTests/Domain/TotalAvecRemiseTest.cs").write_text("namespace eShop.Ordering.UnitTests.Domain;\n\n[TestClass]\npublic class TotalAvecRemiseTest\n{\n" + tests + "}\n", encoding="utf-8")

    def list_by_order(self):
        path = self.folder / "src/Ordering.API/Application/Queries/OrderQueries.cs"
        text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        start = text.index("        return await context.Orders\n")
        path.write_text(text[:start] + """        var commandes = await context.Orders
            .Include(o => o.OrderItems)
            .Where(o => o.Buyer.IdentityGuid == userId)
            .ToListAsync();

        return commandes.Select(o => new OrderSummary
        {
            OrderNumber = o.Id,
            Date = o.OrderDate,
            Status = o.OrderStatus.ToString(),
            Total = Convert.ToDouble(o.GetTotal())
        });
    }
}
""", encoding="utf-8")

    ALSO = {"liste par le total de la commande": lambda t: t.solve_otherwise()}

    def multiply(self):
        self.solve()
        self.edit("src/Ordering.API/Application/Queries/OrderQueries.cs", "oi.UnitPrice * oi.Units - oi.Discount", "(oi.UnitPrice - oi.Discount) * oi.Units")

    WRONG = {"rien": lambda t: None, "un probleme oublie": lambda t: t.solve(but=t.bugs[0]), "liste oubliee": lambda t: t.solve(list_too=False), "remise multipliee": lambda t: t.multiply(), "sans test": lambda t: t.solve(add=False)}

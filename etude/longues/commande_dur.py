"""L'application .NET, plus proche d'un vrai support : six problemes dans cinq fichiers, puis une regle metier qui arrive apres la correction."""
import random

import commande
from commande import HIDDEN, ORDER, TOTAL, Commande

QUERIES = "src/Ordering.API/Application/Queries/OrderQueries.cs"
BUGS = {**commande.BUGS,
        "retard": (ORDER, "if (OrderStatus == OrderStatus.StockConfirmed)", "if (OrderStatus != OrderStatus.Submitted)", "Une commande annulee est repassee en payee, parce que la confirmation du paiement est arrivee en retard. Une commande annulee doit le rester."),
        "carte": ("src/Ordering.Domain/AggregatesModel/BuyerAggregate/Buyer.cs", ".SingleOrDefault(p => p.IsEqualTo(paymentToken));", ".SingleOrDefault(p => p.IsEqualTo(alias));", "Un client qui commande deux fois avec la meme carte la voit en double dans ses moyens de paiement."),
        "postal": ("src/Ordering.API/Application/Validations/CreateOrderCommandValidator.cs", "RuleFor(command => command.ZipCode).NotEmpty();", "RuleFor(command => command.ZipCode).NotNull();", "On recoit des commandes dont le code postal est vide. Elles doivent etre refusees avant d'etre creees, comme pour la ville."),
        "detail": (QUERIES, "State = order.Address.State,", "State = order.Address.City,", "Dans le detail d'une commande, la region affichee est celle de la ville.")}
MORE = '''
    [TestMethod]
    public void retard()
    {
        var c = Commande();
        c.AddOrderItem(1, "a", 10m, 0m, "", 1);
        c.SetAwaitingValidationStatus();
        c.SetStockConfirmedStatus();
        c.SetCancelledStatus();
        try { c.SetPaidStatus(); } catch (OrderingDomainException) { }
        Assert.AreEqual(OrderStatus.Cancelled, c.OrderStatus);
        var bonne = Commande();
        bonne.AddOrderItem(1, "a", 10m, 0m, "", 1);
        bonne.SetAwaitingValidationStatus();
        bonne.SetStockConfirmedStatus();
        bonne.SetPaidStatus();
        Assert.AreEqual(OrderStatus.Paid, bonne.OrderStatus);
    }

    [TestMethod]
    public void carte()
    {
        var client = new Buyer("u1", "nom");
        client.VerifyOrAddPaymentMethod("Visa", "jeton-1", 1);
        client.VerifyOrAddPaymentMethod("Visa du 3", "jeton-1", 2);
        Assert.AreEqual(1, client.PaymentMethods.Count());
        client.VerifyOrAddPaymentMethod("Visa", "jeton-2", 3);
        Assert.AreEqual(2, client.PaymentMethods.Count());
    }

    [TestMethod]
    public void postal()
    {
        var regles = new eShop.Ordering.API.Application.Validations.CreateOrderCommandValidator(Substitute.For<ILogger<eShop.Ordering.API.Application.Validations.CreateOrderCommandValidator>>());
        CreateOrderCommand Demande(string code) => new(new List<eShop.Ordering.API.Application.Models.BasketItem> { new() { ProductId = 1, ProductName = "a", UnitPrice = 10m, Quantity = 1 } }, "u", "nom", "Ville", "1 rue A", "Region", "France", code, "jeton");
        Assert.IsFalse(regles.Validate(Demande("")).IsValid);
        Assert.IsTrue(regles.Validate(Demande("75000")).IsValid);
    }

    private static async Task<(OrderQueries Questions, int Numero, OrderingContext Base)> Enregistrer(params (decimal Prix, decimal Remise, int Unites)[] lignes)
    {
        var options = new DbContextOptionsBuilder<OrderingContext>().UseInMemoryDatabase(Guid.NewGuid().ToString()).Options;
        int numero;
        await using (var db = new OrderingContext(options))
        {
            var client = new Buyer("u1", "nom");
            db.Buyers.Add(client);
            await db.SaveChangesAsync();
            var c = new Order("u1", "nom", new Address("1 rue A", "Ville", "Region", "France", "75000"), "jeton", client.Id);
            var i = 1;
            foreach (var l in lignes) c.AddOrderItem(i++, "a", l.Prix, l.Remise, "", l.Unites);
            db.Orders.Add(c);
            await db.SaveChangesAsync();
            numero = c.Id;
        }
        var neuf = new OrderingContext(options);
        return (new OrderQueries(neuf), numero, neuf);
    }

    [TestMethod]
    public async Task detail()
    {
        var (questions, numero, db) = await Enregistrer((10m, 0m, 1));
        await using var _ = db;
        var vue = await questions.GetOrderAsync(numero);
        Assert.AreEqual("Region", vue.State);
        Assert.AreEqual("Ville", vue.City);
    }
'''
CAP = '''
    [TestMethod]
    public void plafond()
    {
        var c = Commande();
        c.AddOrderItem(1, "a", 10m, 8m, "", 1);
        Assert.AreEqual(5m, c.GetTotal());
        Assert.AreEqual(8m, c.OrderItems.Single().Discount);
        c.AddOrderItem(1, "a", 10m, 0m, "", 1);
        Assert.AreEqual(12m, c.GetTotal());
        c.AddOrderItem(2, "b", 10m, 3m, "", 2);
        Assert.AreEqual(29m, c.GetTotal());
        Assert.ThrowsExactly<OrderingDomainException>(() => c.AddOrderItem(3, "c", 10m, 11m, "", 1));
    }

    [TestMethod]
    public async Task plafond_liste()
    {
        var (questions, _, db) = await Enregistrer((10m, 8m, 1), (10m, 3m, 2));
        await using var __ = db;
        Assert.AreEqual(22d, (await questions.GetOrdersFromUserAsync("u1")).Single().Total, 0.001);
    }
'''
RULE = ("Le service commercial ajoute une regle : dans tous les totaux (detail, brouillon et liste des commandes), la remise d'une ligne compte au plus pour la moitie du montant de la ligne, c'est-a-dire unites x prix. "
        "Au-dela, on n'enleve que la moitie. La remise enregistree sur la ligne ne change pas, et une remise plus grande que le montant de la ligne reste refusee comme aujourd'hui. Ajoute les tests, et verifie que tout passe.")


class CommandeDur(Commande):
    script = 2  # messages prevus ; les autres sont des relances
    title = "Corriger six problemes dans une vraie application .NET, puis ajouter une regle metier"
    BUGS, minimum = BUGS, 5

    def __init__(self, seed, folder):
        super().__init__(seed, folder)
        r = random.Random(f"commande-dur-{seed}")
        self.bugs = sorted(r.sample(sorted(set(BUGS) - set(commande.BUGS)), 3) + r.sample(sorted(commande.BUGS), 2))
        self.second = False

    @property
    def hidden(self):
        return HIDDEN.rstrip()[:-1].rstrip() + "\n" + MORE + (CAP if self.second else "") + "}\n"

    @property
    def names(self):
        return [*self.bugs, "total", "liste", *(["plafond", "plafond_liste"] if self.second else [])]

    def say(self, turn, reply):
        if turn == 0:
            return super().say(0, reply).replace("quatre problemes", "six problemes")
        marks = self.grade()
        left = [b for b in self.names if not marks[b]]
        if self.broken and self.asks < 2:
            self.asks += 1
            return "Le projet ne compile plus chez moi, ou un test ne passe pas : `dotnet run --project tests/Ordering.UnitTests`. Corrige."
        if left and not self.fits and self.asks < 2:
            self.asks += 1
            return "Nos autres programmes ne compilent plus avec ta version : une classe ou une methode publique a change. Remets-la comme avant."
        if left and self.asks < 2:
            self.asks += 1
            if left[0] == "total" and marks["liste"]:
                return "Le support a reessaye : le total d'une commande, dans le detail et le brouillon, ne tient pas compte des remises. Corrige."
            if left[0] == "liste":
                return "Le support a reessaye : dans la liste des commandes, le total ne tient pas compte des remises. Corrige."
            if left[0].startswith("plafond"):
                return "Le service commercial a essaye : " + ("le total de la liste des commandes ne tient pas compte du plafond." if left[0] == "plafond_liste" else "le total d'une commande dont la remise depasse la moitie d'une ligne n'est pas bon.") + " Corrige."
            return "Le support a reessaye, et ce probleme est toujours la : " + (BUGS[left[0]][3] if left[0] in BUGS else TOTAL) + " Corrige."
        if not marks["rien de casse"] and self.asks < 2:
            self.asks += 1
            return f"Quelque chose qui marchait avant ne marche plus : notre test {(self.detail['casses'] or ['du projet'])[0]} echoue. Corrige."
        if not marks["tests ajoutes"] and self.asks < 2:
            self.asks += 1
            return f"Il me faut au moins {self.minimum} nouveaux tests. Ajoute-les."
        if not self.second:
            self.second, self.asks = True, 0
            return RULE if not all(marks.values()) else "Le support confirme que c'est corrige. " + RULE
        return None

    def finish(self):
        self.second = True

    def solve(self, but=None, list_too=True, add=True, cap=True):
        super().solve(but=but, list_too=list_too, add=False)
        if cap and self.second:
            self.cap(list_too)
        if add:
            self.add_tests()

    def cap(self, list_too=True):
        self.edit(ORDER, "_orderItems.Sum(o => o.Units * o.UnitPrice - o.Discount)", "_orderItems.Sum(o => o.Units * o.UnitPrice - Math.Min(o.Discount, o.Units * o.UnitPrice / 2))")
        if list_too:
            self.edit(QUERIES, "oi.UnitPrice * oi.Units - oi.Discount", "oi.UnitPrice * oi.Units - (oi.Discount > oi.UnitPrice * oi.Units / 2 ? oi.UnitPrice * oi.Units / 2 : oi.Discount)")

    def add_tests(self):
        text = "\n".join(f"    [TestMethod]\n    public void Total_{i}()\n    {{\n        var commande = new OrderBuilder(new AddressBuilder().Build()).AddOne(1, \"a\", {10 * i}m, {i}m, \"\", 1).Build();\n        Assert.AreEqual({9 * i}m, commande.GetTotal());\n    }}\n" for i in range(1, 7))
        (self.folder / "tests/Ordering.UnitTests/Domain/TotalAvecRemiseTest.cs").write_text("namespace eShop.Ordering.UnitTests.Domain;\n\n[TestClass]\npublic class TotalAvecRemiseTest\n{\n" + text + "}\n", encoding="utf-8")

    def solve_otherwise(self):
        """La ligne calcule son montant ; la liste charge les commandes."""
        self.solve(list_too=False, cap=False)
        self.edit(ORDER, "_orderItems.Sum(o => o.Units * o.UnitPrice - o.Discount)", "_orderItems.Sum(o => o.Montant())")
        self.edit("src/Ordering.Domain/AggregatesModel/OrderAggregate/OrderItem.cs", "    public void AddUnits(int units)", "    public decimal Montant()\r\n    {\r\n        var brut = Units * UnitPrice;\r\n        return Discount * 2 > brut ? brut / 2 : brut - Discount;\r\n    }\r\n\r\n    public void AddUnits(int units)")
        self.list_by_order()

    def resolve(self, text):
        """La repetition sans Copilot : la reponse a la seconde demande."""
        self.cap()

    ALSO = {"la ligne calcule son montant": lambda t: t.solve_otherwise()}
    def broken_test(self):
        self.solve()
        path = self.folder / "tests/Ordering.UnitTests/Domain/TotalAvecRemiseTest.cs"
        path.write_text(path.read_text(encoding="utf-8").replace("9m, commande", "8m, commande"), encoding="utf-8")

    WRONG = {"rien": lambda t: None, "un test ajoute echoue": lambda t: t.broken_test(), "un probleme oublie": lambda t: t.solve(but=t.bugs[0]), "regle oubliee": lambda t: t.solve(cap=False), "liste oubliee": lambda t: t.solve(list_too=False), "sans test": lambda t: t.solve(add=False)}

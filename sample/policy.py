"""Small synthetic approval policy used to exercise the release checks."""


def can_approve(actor, request):
    return (
        actor["role"] == "manager"
        and actor["tenant"] == request["tenant"]
        and request["status"] == "pending"
        and type(request["amount"]) is int
        and 0 < request["amount"] <= 100
    )

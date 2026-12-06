"""
Presence Defense power class for kirby-cost.

No 6E1 power by this name (HD's own; 6E1 p178 builds one as PRE only vs
Presence Attacks). Costed like Mental Defense (6E1 p247): 1 Character Point
per 1 point of Presence Defense. Reduces
incoming Presence Attack dice as if it were Resistant Defense vs PRE.
"""

from kirby_cost.objects.powers.power import Power


class PresenceDefense(Power, xmlid="PRESENCEDEFENSE"):
    """
    Presence Defense power.

    Defense against Presence Attacks (6E1 p178). Sibling of
    MentalDefense / PowerDefense / FlashDefense — same shape, same
    1-point-per-level cost basis.
    """

    def __init__(self):
        super().__init__()
        self.xmlid = PresenceDefense.XMLID
        self._duration = "CONSTANT"

    @property
    def damage_display(self) -> str:
        return f"{self._levels} points"

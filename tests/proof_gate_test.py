"""The WhatsApp proof screenshots belong to one angle only. Run: python tests/proof_gate_test.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "video-agent"))
from agent import proof   # noqa: E402

yes = ["Maine 5 businesses ko WhatsApp kiya. 4 ne reply nahi diya.", "Maine gym ko message kiya. Koi reply nahi aaya."]
no = ["Instagram ek gali hai. Salon ka naam Google pe nahi aata.", "Paisa kha jata hai. Customer aapko dhundh nahi paata.", "Aapki website bante hi leads aayengi, WhatsApp pe bhi.", ""]
assert proof.relevant(yes) and proof.relevant(["Maine message bheja", "aur no reply mila"])
assert not proof.relevant(no) and not proof.relevant([])
print("proof gate ok")

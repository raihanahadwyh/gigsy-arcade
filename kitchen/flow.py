from crewai.flow.flow import Flow, listen, or_, router, start
from pydantic import BaseModel, Field

import crew
import rules

PROGRESS = {}


class CookState(BaseModel):
    job_id: str = ""
    raw_order: list = Field(default_factory=list)
    ingredients: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    servings: int = 2
    usable: list[str] = Field(default_factory=list)
    rejected: list[str] = Field(default_factory=list)
    set_aside: list[str] = Field(default_factory=list)
    feedback: str = ""
    attempt: int = 0
    rounds: list[dict] = Field(default_factory=list)
    outcome: str = ""
    reason: str = ""
    allergens_found: list[str] = Field(default_factory=list)
    served: dict | None = None


def progress(state, who, text):
    callback = PROGRESS.get(state.job_id)
    if callback:
        callback(who, text)


class CookingFlow(Flow[CookState]):
    @start()
    def inspect_pantry(self):
        progress(self.state, "inspector", "Inspector Ina is checking the fridge…")
        report = crew.inspect_pantry(self.state.ingredients)
        listed = set(self.state.ingredients)
        usable = [i.strip().lower() for i in report.usable if i.strip().lower() in listed]
        self.state.rejected = [i for i in self.state.ingredients if i not in usable]
        safe = []
        for item in usable:
            (self.state.set_aside if rules.unsafe(item, self.state.allergies) else safe).append(item)
        self.state.usable = safe
        for item in self.state.rejected:
            progress(self.state, "inspector", f"Inspector Ina tossed out \"{item}\". That's not food!")
        for item in self.state.set_aside:
            progress(self.state, "inspector", f"Inspector Ina set aside \"{item}\" because of the customer's allergy.")

    @listen(or_(inspect_pantry, "redo"))
    def cook(self):
        if not self.state.usable:
            return None
        self.state.attempt += 1
        progress(self.state, "chef", f"Chef Arif is cooking (try {self.state.attempt} of {rules.MAX_ATTEMPTS})…")
        recipe, nutrition = crew.cook(self.state.usable, self.state.allergies, self.state.servings, self.state.feedback)
        progress(self.state, "nutritionist", "Dr. Nutri is checking the food groups…")
        return {"recipe": recipe, "nutrition": nutrition}

    @router(cook)
    def check_and_judge(self, dish):
        if not dish:
            self.state.reason = "The inspector found no usable food in the fridge."
            return "refuse"
        recipe, nutrition = dish["recipe"], dish["nutrition"]
        text = " ".join([recipe.title] + recipe.ingredients + recipe.steps)
        clashes = rules.unsafe(text, self.state.allergies)
        if clashes:
            self.state.allergens_found = clashes
            self.state.outcome = "refused_allergy"
            self.state.reason = "Safety stop! The recipe contains " + ", ".join(clashes) + ", and the customer is allergic."
            self.state.served = {"recipe": recipe.model_dump()}
            progress(self.state, "safety", self.state.reason)
            return "refuse"
        progress(self.state, "critic", "Critic Coco picks up a fork…")
        verdict = crew.judge(recipe, self.state.raw_order)
        self.state.rounds.append({"attempt": self.state.attempt, "score": verdict.score, "comment": verdict.comment})
        progress(self.state, "critic", f"Critic Coco gives it {verdict.score}/10.")
        if verdict.score >= rules.PASS_SCORE:
            self.state.served = {"recipe": recipe.model_dump(), "nutrition": nutrition.model_dump(),
                                 "verdict": verdict.model_dump()}
            return "serve"
        if self.state.attempt < rules.MAX_ATTEMPTS:
            self.state.feedback = verdict.improvement
            progress(self.state, "critic", "Back to the kitchen! The critic wants it better.")
            return "redo"
        self.state.reason = f"The critic wasn't happy after {rules.MAX_ATTEMPTS} tries. Real kitchens don't serve a dish they're not proud of."
        self.state.served = {"recipe": recipe.model_dump(), "verdict": verdict.model_dump()}
        return "refuse"

    @listen("serve")
    def serve_dish(self):
        self.state.outcome = "served"
        progress(self.state, "pass", "Order up! The dish is served.")

    @listen("refuse")
    def refuse_dish(self):
        if not self.state.outcome:
            self.state.outcome = "refused"
        progress(self.state, "pass", "The dish was not served.")

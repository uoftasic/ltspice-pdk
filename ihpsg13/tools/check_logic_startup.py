"""Retest recovered package batches with a larger DC iteration budget."""

from verify_package import WORK, EXAMPLES, example, logic, prepare, simulate, write, OUT
from convergence import LOGIC_STARTUP


def retry(folder, name, deck, solver):
    modified = deck.replace("\n.end\n", f"\n.options {LOGIC_STARTUP}\n.end\n")
    if deck == modified:
        raise ValueError("Missing .end")
    data, recovered = simulate(folder, name, modified, solver, False)
    if recovered:
        raise ValueError(f"{solver} {name} still needed stepping")
    return data


def main():
    prepare(True)
    lines = [
        "# Logic startup with a higher DC iteration limit",
        "",
        "Run after verify_package.py. The baseline is the extracted ZIP. Only previously recovered batches",
        "and the divider are repeated with `.options itl1=500`. This changes the circuit-wide Newton iteration",
        "limit for the operating point. The model, transient method, tolerances and test vectors stay unchanged.",
        "Every listed rerun converged without stepping. Output samples had to be within 20% of the expected rail.",
        "",
        "| Solver | Case | Result |",
        "| --- | --- | --- |",
    ]
    for solver, subdir in [("Normal", "normal"), ("Alternate", "logic")]:
        base = WORK / subdir / "native"
        folder = WORK / subdir / "startup"
        for c in logic.TESTS:
            for group, names in logic.groups():
                tag = c + "_" + group
                deck = logic.deck(names, c, False)
                _, recovered = simulate(base, tag, deck, solver, True)
                if not recovered:
                    continue
                scores = logic.score(retry(folder, tag, deck, solver), names, c)
                worst = max(row["worst_rail_error"] for row in scores.values())
                if worst > 0.2:
                    raise ValueError(tag)
                lines.append(f"| {solver} | {tag} | {worst:.4%} worst rail error |")
        deck = (
            (EXAMPLES / "logic_divider.cir")
            .read_text()
            .replace("../stdcells/", logic.LIB.parent.as_posix() + "/")
        )
        result = example("logic_divider", retry(folder, "divider", deck, solver))
        lines.append(f"| {solver} | TT divider | {result} |")
        print(solver, result, flush=True)
    write(OUT / "validation/stdcells/startup.md", lines)


if __name__ == "__main__":
    main()

"""Technology stacks, as they show up in titles and adverts.

A profile names its primary stacks (what it works in) and the stacks it avoids. For an avoided
stack:
  * strict  in the title     -> not for you, whatever the advert says;
  * soft    in the title     -> not for you unless the advert is strongly on-focus;
  * body    counted in the advert; if it outnumbers your primary stack the role is really in
            that stack even when the title is neutral (an "Artificial Intelligence Engineer"
            whose stack was Java/Kotlin + Spring Boot with no Python at all);
  * role    a pattern describing the role in the body (full-stack, hardware), with a minimum
            count before it counts. Not checked when the title already says the role is on-focus
            (an AI title always; role_exempt adds more).
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Stack:
    id: str
    label: str
    strict: str = ""
    soft: str = ""
    body: str = ""
    title: str = ""        # title mention used by the dominance rule
    role: str = ""
    role_min: int = 1
    role_exempt: str = ""  # titles for which the role pattern is not checked ("@core": focus core titles)


STACKS = {
    "python": Stack("python", "Python",
                    body=r"\b(python|fastapi|django|flask|pydantic|langchain|llamaindex)\b",
                    title=r"\bpython\b"),
    "java": Stack("java", "Java / JVM",
                  strict=r"\b(java expert|java/spring)\b",
                  soft=r"\b(java\s*(?:1[0-9]|8|se|ee)?\b|j2ee|spring boot)",
                  body=r"\b(java ?\d*|spring boot|spring framework|jvm|kotlin|maven|gradle|hibernate)\b",
                  title=r"\bjava\b(?!script)"),
    "php": Stack("php", "PHP", strict=r"\b(symfony|\bphp\b|laravel)\b", soft=r"\b(\bphp\b|laravel|symfony)"),
    "dotnet": Stack("dotnet", ".NET / C#",
                    strict=r"\b(c#|dotnet|vb\.net|asp\.net)\b|(?<![a-z])\.net\b", soft=r"\b(\.net\b|c#)"),
    "cpp": Stack("cpp", "C++", soft=r"c\+\+"),
    "node": Stack("node", "Node.js", soft=r"\b(node\.?js\b)"),
    "rust": Stack("rust", "Rust", soft=r"\b(\brust\b)"),
    "go": Stack("go", "Go", soft=r"\b(golang|\bgo developer\b)"),
    "frontend": Stack("frontend", "Front-end", soft=r"\b(front[\s\-]?end|frontend|angular|vue\.js)"),
    "mobile": Stack("mobile", "Mobile", soft=r"\b(react native|ios\b|android\b)"),
    "qa": Stack("qa", "QA / testing", soft=r"\b(\bqa\b|engineer in test|test automation|sdet)"),
    "enterprise": Stack("enterprise", "Enterprise platforms (SAP, Salesforce, ServiceNow, Talend)",
                        soft=r"\b(talend|abap|salesforce|servicenow)"),
    "hardware": Stack(
        "hardware", "Hardware / embedded / compilers",
        strict=r"\b(silicon|asic|fpga|\brtl\b|verilog|vhdl|chip design|hardware[- ]software co-?design|"
               r"system[- ]on[- ]chip|\bsoc (?:sw|software|design|verification|integration|platform)\b|"
               r"hardware (?:ai )?engineer|embedded (?:ai )?engineer|ml accelerator|tpu|firmware|"
               r"embedded systems?|device driver|compiler (?:engineer|development|backend))\b",
        soft=r"\b(embedded|firmware)",
        role=r"\b(silicon|asic|fpga|\brtl\b|verilog|vhdl|chip design|hardware[- ]software co-?design|"
             r"system[- ]on[- ]chip|\bsoc (?:sw|software|design|verification|integration|platform)\b|"
             r"hardware (?:ai )?engineer|embedded (?:ai )?engineer|ml accelerator|tpu|firmware|"
             r"embedded systems?|device driver|compiler (?:engineer|development|backend))\b",
        role_min=5, role_exempt="@core"),
    # Narrow on purpose: a passing mention of a full-stack team is not a full-stack job. Anchoring
    # on the hiring verb ("Bonne Idée IA recrute un·e Software Engineer IA / Full-Stack") keeps it
    # off backend roles that merely mention working with one.
    "fullstack": Stack(
        "fullstack", "Full-stack",
        strict=r"\b(full[\s\-]?stack|fullstack)\b",
        role=r"(?:role|position|work|job) is full[\s-]?stack|full[\s-]?stack (?:role|position|engineer|developer)|"
             r"you (?:will )?work full[\s-]?stack|end-to-end across front(?:-| )?end and back(?:-| )?end|"
             r"(?:recrut\w*|recherch\w*|looking for|hiring|we are seeking|we seek)[^.\n]{0,60}full[\s-]?stack",
        role_exempt=r"\bback[\s\-]?end\b"),
}


def rx(pattern):
    return re.compile(pattern, re.I) if pattern else None

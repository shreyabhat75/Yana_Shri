// Older versions of /chat collapsed every newline into a space. Recover the
// block boundaries before handing those replies to the normal Markdown renderer.
function separateHeading(line) {
  // A title and its introductory sentence can share a line even after the
  // list markers have been restored. Keep parenthetical titles together.
  return line
    .replace(/^(#{1,6} (?:Overview|Summary|Sources|References|Key Principles & Theory)) +/i, "$1\n\n")
    .replace(/^(#{1,6} [^.!?\n]{2,90}?\)) +(?=[A-Z])/, "$1\n\n")
    .replace(/^(#{1,6} [^.!?\n]{2,90}?) +(?=(?:Here|These|This|Many|The|In|A|An|You|Try|Start) [a-z])/, "$1\n\n");
}

function styleListItem(line) {
  return line
    // Put long scales on their own line so the title and number stay together.
    .replace(/^- (?:\*\*)?([\p{L} -]+?)(?:\*\*)? \((Sa(?:, (?:Ri|Ga|Ma|Pa|Dha|Ni|Sa)[123'′]?){3,})\) [-–—] (\d+(?:st|nd|rd|th) Melakarta)$/iu,
      (_, name, notes, number) => "- **" + name + "** · " + number + "  \n  `" + notes.replaceAll(", ", " ") + "`")
    .replace(/^(- |\d+[.)] )([\p{L}][\p{L}\d &()'-]{1,48}): +/u, "$1**$2:** ");
}

function restoreSection(section) {
  // Only treat a number as a list marker when there is a sequence. This
  // avoids splitting frequencies, page numbers and notes such as Ri1.
  const numbered = /(?:^| )1[.)] .+ 2[.)] /.test(section);
  const bullets = /(?:^| )\* .+ \* |: \* |\\\* |[•◦]|^#{1,6} .+ \* /.test(section);
  let text = section;
  if (numbered) {
    let next = 1;
    text = text.replace(/(?:^| +)(\d{1,2})([.)]) +/g, (match, n, stop) => {
      if (Number(n) !== next) return match;
      next++;
      return "\n" + n + stop + " ";
    });
  }
  if (bullets) text = text.replace(/(?:^| +)(?:\\?\*|[•◦]) +/g, "\n- ");
  if (/^#{1,6} |: - | - .+ - /.test(section)) {
    text = text.replace(/ +-(?= (?:\*\*|[A-Z]))/g, "\n-");
  }

  return text.trim().split("\n").map(line => {
    if (line.startsWith("#")) return separateHeading(line);
    if (/^(?:-|\d+[.)]) /.test(line)) return styleListItem(line);
    if (line.length > 300) return line.replace(/([.!?]) +(?=[A-Z])/g, "$1\n\n");
    return line;
  }).join("\n");
}

export function formatChatAnswer(answer) {
  const text = answer.trim().replace(/\r\n?/g, "\n")
    .replace(/^(?:#{1,6} +)?(?:\*\*)?Direct Answer\b:?(?:\*\*)?:?\s+/i, "");
  // Leave structured replies, including tables, nested lists and code, intact.
  if (text.includes("\n")) return text;

  // Protect note sequences and arithmetic such as 6 * 6 * 2 from bullet repair.
  const code = [];
  const protectedText = text.replace(/`[^`]+`|\d+(?: +\* +\d+)+/g, span => "\uE000" + (code.push(span) - 1) + "\uE000");
  return protectedText
    .split(/ +(?:--- +)?(?=#{1,6} )| +--- +(?=\*\*)| +(?=> \*\*Reference Sources)/)
    .map(restoreSection)
    .join("\n\n")
    .replace(/\uE000(\d+)\uE000/g, (match, index) => code[index] ?? match);
}

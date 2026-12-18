"use strict";

// Only the parser generates markup. Never evaluate raw GitHub HTML or load
// embedded media just because someone opened a card.
const renderMarkdown = (() => {
  const md = window.markdownit({ html: false, breaks: true, linkify: true });
  const escape = md.utils.escapeHtml;
  md.validateLink = (raw) => {
    try {
      const url = new URL(raw);
      return ["https:", "http:"].includes(url.protocol) &&
        !!url.hostname && !url.username && !url.password;
    } catch {
      return false;
    }
  };
  function link(url) {
    return '<a data-act="markdownLink" href="' + escape(url) +
      '" title="' + escape(url) + '">';
  }
  md.renderer.rules.link_open = (tokens, i, options, env) => {
    env.inLink = true;
    return link(tokens[i].attrGet("href"));
  };
  md.renderer.rules.link_close = (tokens, i, options, env) => {
    env.inLink = false;
    return "</a>";
  };
  md.renderer.rules.image = (tokens, i, options, env) => {
    const alt = escape(tokens[i].content || "Open image");
    return env.inLink ? alt : link(tokens[i].attrGet("src")) + alt + "</a>";
  };
  md.renderer.rules.text = (tokens, i, options, env) => {
    const text = escape(tokens[i].content);
    if (!env.repo || env.inLink) return text;
    return text.replace(/(^|[\s(])#([1-9]\d{0,9})\b/g, (_, prefix, number) =>
      prefix + link(env.repo + "/issues/" + number) + "#" + number + "</a>");
  };

  // Read-only task markers. Markdown lists can be nested and contain rich text.
  md.core.ruler.after("inline", "taskMarkers", ({ tokens }) => {
    for (let i = 2; i < tokens.length; i++) {
      if (tokens[i].type !== "inline" || tokens[i-1].type !== "paragraph_open" ||
          tokens[i-2].type !== "list_item_open") continue;
      const first = tokens[i].children[0];
      if (first?.type !== "text") continue;
      const marker = /^\[([ xX])\](?:\s+|$)/.exec(first.content);
      if (!marker) continue;
      first.content = first.content.slice(marker[0].length);
      tokens[i-2].attrSet("class", marker[1] === " " ? "mdTask" : "mdTask checked");
    }
  });

  return (source, issueURL = "") => {
    const repo = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+(?=\/(issues|pull)\/)/i.exec(issueURL)?.[0];
    try {
      return md.render(source || "", { repo });
    } catch {
      return '<div class="mdRaw">' + escape(source || "") + "</div>";
    }
  };
})();

"""Local MCP server. Tools return confirmed facts only."""

from __future__ import annotations

from personal_ontology.graph_api import GraphAPI

INSTRUCTIONS = (
    "Personal Ontology is a local graph of people, organizations, events, and "
    "relations. Every fact you receive has been confirmed by the user. Pending "
    "identity merges and unconfirmed key relationships (family, school, employer) "
    "are omitted on purpose — do not guess them and do not treat a similar name "
    "as the same person. When you answer from this graph, cite evidence ids and "
    "call get_evidence before explaining how you know. The evidence locators "
    "point at mail and chat on this machine; do not send raw mailbox contents "
    "anywhere else."
)

TOOL_NAMES = (
    "search_entities",
    "get_entity",
    "get_relations",
    "get_brief",
    "list_events",
    "get_evidence",
)


def build_server(api: GraphAPI):
    from mcp.server import MCPServer

    mcp = MCPServer(
        "personal-ontology",
        instructions=INSTRUCTIONS,
    )

    @mcp.tool()
    def search_entities(query: str = "", kind: str | None = None, limit: int = 20) -> dict:
        """Search confirmed people, organizations, and events.

        Pending identities and rejected merges are not included.
        kind is person, organization, event, or empty for all.
        """
        return api.search_entities(query=query, kind=kind, limit=limit)

    @mcp.tool()
    def get_entity(entity_id: str) -> dict:
        """Fetch one confirmed entity and its confirmed relations.

        Returns an error if the id is missing or still pending.
        """
        return api.get_entity(entity_id)

    @mcp.tool()
    def get_relations(entity_id: str, type: str | None = None) -> dict:
        """List confirmed relations for one entity.

        Unconfirmed family, school, and employer links are absent.
        """
        return api.get_relations(entity_id, type=type)

    @mcp.tool()
    def get_brief(name_or_id: str) -> dict:
        """Confirmed brief for a person: household, interests, school, events.

        Use this for questions such as a gift for a child. Each interest
        carries evidence ids. Call get_evidence before saying how you know.
        If several people match, do not pick one by merging similar names.
        """
        return api.get_brief(name_or_id)

    @mcp.tool()
    def list_events(person: str | None = None, limit: int = 20) -> dict:
        """List confirmed events, optionally those linked to one person."""
        return api.list_events(person=person, limit=limit)

    @mcp.tool()
    def get_evidence(
        entity_id: str | None = None,
        relation_id: str | None = None,
        evidence_id: str | None = None,
    ) -> dict:
        """Return confirmed evidence pointers for a fact.

        Each item has a source, a locator (gmail message id or wechat chat
        and message id), a short snippet, and what it supports. This is the
        answer to "how did you know?". Pending evidence is not returned.
        """
        return api.get_evidence(
            entity_id=entity_id,
            relation_id=relation_id,
            evidence_id=evidence_id,
        )

    return mcp

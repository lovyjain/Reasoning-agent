# AZ-204 Internal Study Notes (Synthetic)

> Synthetic document for demonstration only.

## Azure App Service

Azure App Service hosts web applications, REST APIs, and mobile back ends.
Key exam topics: deployment slots for staged rollouts, autoscaling rules,
app settings and connection strings, and diagnostic logging. Deployment
slots allow swapping staging into production with no downtime, and a swap
can be rolled back by swapping again.

## Azure Functions

Azure Functions is a serverless compute service. Key exam topics: triggers
(HTTP, Timer, Blob, Queue, Event Grid) and bindings (input and output),
the Consumption versus Premium hosting plans, and Durable Functions for
stateful orchestration patterns such as function chaining and fan-out/fan-in.
Cold start affects the Consumption plan; the Premium plan provides
pre-warmed instances.

## Blob Storage

Blob Storage stores unstructured data. Key exam topics: access tiers
(Hot, Cool, Archive), lifecycle management policies that move blobs between
tiers, shared access signatures (SAS) for delegated access, and immutable
storage for compliance. Archive tier data must be rehydrated before reads.

## Cosmos DB

Cosmos DB is a globally distributed NoSQL database. Key exam topics:
consistency levels (Strong, Bounded Staleness, Session, Consistent Prefix,
Eventual), partition key design for even throughput distribution, and
request units (RUs) as the currency of provisioned throughput.

## API Management

API Management fronts back-end APIs with policies. Key exam topics:
inbound and outbound policies, rate limiting with rate-limit-by-key,
response caching, and validating JWTs at the gateway.

## Authentication and Authorization

Key exam topics: Microsoft Entra ID app registrations, the OAuth 2.0
authorization code flow, managed identities for service-to-service calls
without secrets, and using Microsoft Graph with delegated versus
application permissions. Shared access signatures and account keys should
be replaced with managed identity wherever possible.

## Monitoring and Troubleshooting

Key exam topics: Application Insights for distributed tracing and custom
telemetry, Kusto (KQL) basics for log queries, availability tests, and
alert rules with action groups.

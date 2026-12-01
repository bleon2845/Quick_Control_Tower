export const SELECT_SERVICE_EVENT = "qct:select-service";

export type ServiceChoice = "local" | "ftl" | "ltl" | "dray" | "cross";

export function selectService(id: ServiceChoice) {
  window.dispatchEvent(new CustomEvent<ServiceChoice>(SELECT_SERVICE_EVENT, { detail: id }));
}

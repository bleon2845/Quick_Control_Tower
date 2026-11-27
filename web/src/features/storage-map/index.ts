export { StorageMapStage } from "@/features/storage-map/components/StorageMapStage";
export {
  fetchWarehouseLocationCatalog,
  fetchWarehouseOccupancy,
  syncWarehouseLocationCatalog,
} from "@/features/storage-map/catalog";
export { clientColorMap, rankClients, slotColorMap } from "@/features/storage-map/clients";
export { layoutFromCatalog } from "@/features/storage-map/layout";
export type { OccupiedSlot, WarehouseLocationCatalog, WarehouseOccupancy } from "@/features/storage-map/types";

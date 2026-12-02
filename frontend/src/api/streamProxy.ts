import api from '@/api/index'
import type { StreamProxy, PortItem } from '@/types'

export function createStreamProxy(clusterId: number, data: Partial<StreamProxy>) {
  return api.post<StreamProxy>(`/clusters/${clusterId}/stream-proxies`, data)
}

export function updateStreamProxy(clusterId: number, proxyId: number, data: Partial<StreamProxy>) {
  return api.put<StreamProxy>(`/clusters/${clusterId}/stream-proxies/${proxyId}`, data)
}

export function detectPorts(clusterId: number, nodeId: number, excludeProxyId?: number, excludePort?: number) {
  return api.post<{ ports: PortItem[] }>(`/clusters/${clusterId}/stream-proxies/detect-ports`, {
    node_id: nodeId,
    exclude_proxy_id: excludeProxyId,
    exclude_port: excludePort,
  })
}

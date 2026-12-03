import { useEffect, useRef } from 'react'
import L from 'leaflet'

const SEVERITY_COLORS = {
  LOW: '#10b981',
  MEDIUM: '#f59e0b',
  HIGH: '#f97316',
  CRITICAL: '#dc2626',
}

export default function LeafletMap({
  center = [12.9716, 77.5946],
  zoom = 13,
  markers = [],
  selectable = false,
  selectedPosition = null,
  onSelectPosition = null,
  onMarkerClick = null,
  showHeatmap = false,
  clusterNearby = false,
  heightClass = 'h-80',
}) {
  const mapContainerRef = useRef(null)
  const mapInstanceRef = useRef(null)
  const layerGroupRef = useRef(null)
  const selectedMarkerRef = useRef(null)

  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return

    const map = L.map(mapContainerRef.current, {
      center,
      zoom,
      scrollWheelZoom: true,
    })

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    layerGroupRef.current = L.layerGroup().addTo(map)
    mapInstanceRef.current = map

    return () => {
      map.remove()
      mapInstanceRef.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapInstanceRef.current
    if (!map) return
    const handleClick = (e) => {
      if (selectable && onSelectPosition) {
        onSelectPosition({ lat: Number(e.latlng.lat.toFixed(6)), lng: Number(e.latlng.lng.toFixed(6)) })
      }
    }
    map.on('click', handleClick)
    return () => {
      map.off('click', handleClick)
    }
  }, [selectable, onSelectPosition])

  useEffect(() => {
    const map = mapInstanceRef.current
    if (!map || !selectedPosition) return
    if (selectedMarkerRef.current) {
      selectedMarkerRef.current.remove()
    }
    selectedMarkerRef.current = L.circleMarker([selectedPosition.lat, selectedPosition.lng], {
      radius: 10,
      color: '#0f2544',
      weight: 3,
      fillColor: '#0d9488',
      fillOpacity: 0.9,
    })
      .bindPopup(`Selected Location<br/>${selectedPosition.lat.toFixed(5)}, ${selectedPosition.lng.toFixed(5)}`)
      .addTo(map)
    map.setView([selectedPosition.lat, selectedPosition.lng], Math.max(map.getZoom(), 14))
  }, [selectedPosition])

  useEffect(() => {
    const layer = layerGroupRef.current
    const map = mapInstanceRef.current
    if (!layer || !map) return
    layer.clearLayers()

    if (showHeatmap && markers.length > 0) {
      markers.forEach((m) => {
        const col = SEVERITY_COLORS[m.severity] || '#f59e0b'
        L.circle([m.latitude, m.longitude], {
          radius: m.severity === 'CRITICAL' ? 280 : m.severity === 'HIGH' ? 220 : 160,
          color: 'transparent',
          fillColor: col,
          fillOpacity: 0.28,
        }).addTo(layer)
      })
    }

    if (clusterNearby && markers.length > 1) {
      // Lightweight grid clustering (~400m cells)
      const buckets = new Map()
      markers.forEach((m) => {
        const key = `${Math.round(m.latitude * 250)}_${Math.round(m.longitude * 250)}`
        if (!buckets.has(key)) buckets.set(key, [])
        buckets.get(key).push(m)
      })

      buckets.forEach((group) => {
        if (group.length === 1) {
          addSingleMarker(group[0], layer, onMarkerClick)
        } else {
          const avgLat = group.reduce((s, x) => s + x.latitude, 0) / group.length
          const avgLng = group.reduce((s, x) => s + x.longitude, 0) / group.length
          const hasCritical = group.some((g) => g.severity === 'CRITICAL')
          const icon = L.divIcon({
            className: 'custom-cluster-pin',
            html: `<div style="background:${hasCritical ? '#dc2626' : '#0f2544'};color:#fff;border:3px solid #fff;border-radius:9999px;width:36px;height:36px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;box-shadow:0 3px 10px rgba(0,0,0,0.28)">${group.length}</div>`,
            iconSize: [36, 36],
            iconAnchor: [18, 18],
          })
          const cm = L.marker([avgLat, avgLng], { icon }).addTo(layer)
          cm.bindPopup(
            `<b>${group.length} Clustered Issues</b><br/>` +
              group.slice(0, 4).map((g) => `${g.complaint_code} (${g.severity})`).join('<br/>')
          )
          cm.on('click', () => {
            if (onMarkerClick) onMarkerClick(group[0])
          })
        }
      })
    } else {
      markers.forEach((m) => addSingleMarker(m, layer, onMarkerClick))
    }
  }, [markers, showHeatmap, clusterNearby, onMarkerClick])

  return <div ref={mapContainerRef} className={`w-full ${heightClass} rounded-xl border border-slate-200 overflow-hidden`} />
}

function addSingleMarker(m, layer, onMarkerClick) {
  const color = SEVERITY_COLORS[m.severity] || '#0d9488'
  const marker = L.circleMarker([m.latitude, m.longitude], {
    radius: m.severity === 'CRITICAL' ? 10 : 8,
    color: '#ffffff',
    weight: 2,
    fillColor: color,
    fillOpacity: 0.92,
  }).addTo(layer)

  marker.bindPopup(
    `<div style="min-width:170px">
      <div style="font-weight:700;color:#0f2544">${m.complaint_code}</div>
      <div style="font-size:12px;text-transform:capitalize">${(m.category || '').replaceAll('_', ' ')}</div>
      <div style="font-size:11px;margin-top:3px">Severity: <b>${m.severity}</b> | ${m.status}</div>
      ${m.address ? `<div style="font-size:11px;color:#475569;margin-top:2px">${m.address}</div>` : ''}
    </div>`
  )
  marker.on('click', () => {
    if (onMarkerClick) onMarkerClick(m)
  })
}

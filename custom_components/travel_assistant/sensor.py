from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from .const import DOMAIN
from .entity import TravelEntity
from .hotel import hotel_price_confirmed
from .search import total_budget, notify_services, budget_person_count, party_count

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    keys=["lowest_price", "budget", "matches", "search_status", "last_success", "favorites"]
    if coordinator.settings.get("travel_type")=="hotel":keys.append("observed_hotel_price")
    async_add_entities([TravelSensor(coordinator, entry, k) for k in keys])

class TravelSensor(TravelEntity, SensorEntity):
    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator, entry, key)
        self.key = key
        if key in ("lowest_price", "budget", "observed_hotel_price"):
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_native_unit_of_measurement = "NOK"
            if key == "lowest_price":
                self._attr_state_class = SensorStateClass.MEASUREMENT
        elif key == "last_success":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def available(self):
        return self.key in ("search_status","last_success","budget","favorites") or super().available

    @property
    def native_value(self):
        data = self.coordinator.data or {}
        if self.key == "favorites":
            return len(self.coordinator.favorites)
        if self.key == "budget":
            return total_budget(self.coordinator.settings)
        if self.key == "last_success":
            return self.coordinator.last_success
        if self.key == "search_status":
            return data.get("status") if self.coordinator.last_update_success else "api_error"
        if self.key == "matches":
            return len(data.get("matches", [])) if data.get("status") == "ok" or (data.get("status") == "partial" and data.get("matches")) else None
        offers = data.get("offers", [])
        if self.key=="observed_hotel_price":
            return offers[0]["total_price"] if offers else None
        return next((o["total_price"] for o in offers if hotel_price_confirmed(o)),None)

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        if self.key == "search_status":
            return {**self.travel_metadata,"watch_enabled":self.coordinator.settings["enabled"],"price_drop_percent":self.coordinator.settings["price_drop_percent"],**self.coordinator.last_search_stats,**(self.coordinator.hotel_client.diagnostics() if self.coordinator.settings.get("travel_type")=="hotel" else self.coordinator.pool.diagnostics()),"watch_mode":self.coordinator.settings["watch_mode"],"watch_priority":self.coordinator.settings.get("watch_priority","normal"),"notification_count":len(notify_services(self.coordinator.settings)),"configured_interval":self.coordinator.settings["interval"],"schedule_mode":self.coordinator.schedule_mode,"search_times":self.coordinator.search_times,"effective_interval":self.coordinator.update_interval.total_seconds()/60 if self.coordinator.update_interval else None}
        if self.key == "budget":
            return {**self.travel_metadata,"configured_budget":self.coordinator.settings["budget"],"budget_persons":budget_person_count(self.coordinator.settings),"party_count":party_count(self.coordinator.settings),"adults":self.coordinator.settings["adults"],"children":self.coordinator.settings["children"],"infants":self.coordinator.settings["infants"],"budget_mode":self.coordinator.settings["budget_mode"],"travel_type":self.coordinator.settings.get("travel_type","package")}
        if self.key == "favorites":
            current = data.get("favorite_offers", {}) if self.coordinator.last_update_success and data.get("status") in ("ok","partial") else {}
            linked={entry.data.get("favorite_hotel_key"):entry.entry_id for entry in self.hass.config_entries.async_entries(DOMAIN) if entry.unique_id and entry.unique_id.startswith("favorite:"+self.coordinator.entry.entry_id+":")}
            return {**self.travel_metadata,"hotels": [{**hotel,"watch_entry_id":linked.get(key), "hotel_key": key, "current_offer": current.get(key), "observed_at": self.coordinator.last_success.isoformat() if key in current and self.coordinator.last_success else None} for key, hotel in self.coordinator.favorites.items()]}
        if self.key=="observed_hotel_price":
            best=next(iter(data.get("offers",[])),{}) if self.coordinator.last_update_success else {}
            return {**self.travel_metadata,"tax_status":best.get("tax_status"),"check_in":best.get("departure_date"),"check_out":best.get("return_date"),"sales_market":best.get("sales_market"),"booking_price_guaranteed":False}
        if self.key != "lowest_price" or not self.coordinator.last_update_success:
            return self.travel_metadata.copy()
        offers = data.get("offers", [])
        return {**self.travel_metadata,"archive_settings":self.coordinator.archive.policy.copy(),"history_database_bytes":self.coordinator.database_bytes,"history_status":"error" if self.coordinator.history_error else "ok","best_offer": next((o for o in offers if hotel_price_confirmed(o)),None), "lowest_observed_offer": offers[0] if offers else None, "offers": offers[:25], "snapshot": data.get("snapshot"), "returned_offer_count": data.get("count", 0), "source": "Google Hotels via SerpApi" if self.coordinator.settings.get("travel_type")=="hotel" else "Nordiske reise-API-er", "price_type": "observed_api_total", "booking_price_guaranteed": False}

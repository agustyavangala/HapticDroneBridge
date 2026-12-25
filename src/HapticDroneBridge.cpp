#include <iostream>
#include <memory>
#include <mavsdk/mavsdk.hpp>
#include <mavsdk/plugins/mavlink_direct/mavlink_direct.hpp>
#include <optional>
#include <stdexcept>
#include <string>
#include <chai3d.h>

using chai3d::cGenericHapticDevicePtr;
using chai3d::cHapticDeviceHandler;
using namespace mavsdk;

class HapticDroneBridge
{
    private:
    // Finds CHAI3D-compatible haptic devices and provides access to the selected device.
    cHapticDeviceHandler handler;

    // Shared pointer to the haptic device selected by handler; keeps that device available
    // while the bridge reads input from it or sends feedback to it.
    cGenericHapticDevicePtr device;

    // Owns MAVSDK's connections and discovered systems. It must outlive system and every
    // MAVSDK plugin created from that system.
    Mavsdk mavsdk{Mavsdk::Configuration{ComponentType::GroundStation}};

    // Optional token for the transport connection, retained so the destructor can remove
    // that specific connection during shutdown.
    std::optional<Mavsdk::ConnectionHandle> connection_handle;

    // The discovered autopilot; MAVSDK plugins use this shared System to communicate with
    // the vehicle. It must not outlive mavsdk.
    std::shared_ptr<System> system;

    // Raw MAVLink access for this vehicle. A pointer is used because the plugin can only be
    // constructed after system discovery, and it must be destroyed before system.
    std::unique_ptr<MavlinkDirect> mavlink_direct;

    public:
    // Establishes the haptic-device and MAVLink sides of the bridge. connection_url selects
    // the transport and endpoint, for example a serial port or UDP address.
    explicit HapticDroneBridge(const std::string& connection_url)
    {
        // Select device zero; fail construction rather than leaving a bridge without haptic
        // input or feedback hardware.
        if (!handler.getDevice(device, 0) || !device) {
            throw std::runtime_error("No haptic device found");
        }

        // Open the requested MAVLink transport and retain its handle for explicit cleanup.
        // connection_result reports whether MAVSDK accepted the connection; handle identifies
        // this connection so it can later be removed without affecting other connections.
        auto [connection_result, handle] =
            mavsdk.add_any_connection_with_handle(connection_url);
        if (connection_result != ConnectionResult::Success) {
            throw std::runtime_error("Failed to add MAVSDK connection");
        }
        connection_handle = handle;

        std::cout << "Waiting for system to connect..." << std::endl;
        // Wait up to three seconds for an autopilot heartbeat and keep the resulting System
        // so the plugin and later bridge logic can communicate with that vehicle.
        auto discovered_system = mavsdk.first_autopilot(3.0);
        if (!discovered_system) {
            throw std::runtime_error("Timed out waiting for autopilot");
        }

        system = *discovered_system;
        // Bind raw MAVLink access to the discovered vehicle, not just to the transport.
        mavlink_direct = std::make_unique<MavlinkDirect>(system);
    }

    ~HapticDroneBridge()
    {
        // Release objects that depend on the System before releasing the System itself.
        mavlink_direct.reset();
        system.reset();
        // Remove the transport explicitly; MAVSDK remains alive until after this call.
        if (connection_handle) {
            mavsdk.remove_connection(*connection_handle);
        }
    }

    static int main(int argc, char* argv[])
    {
        // argv[1] must contain the MAVSDK connection URL; argv[0] is the executable name.
        if (argc < 2) {
            std::cerr << "Usage: HapticDroneBridge <connection-url>" << std::endl;
            return 1;
        }

        std::cout << "HapticDroneBridge started." << '\n';

        try {
            // Owns the devices, connection, System, and plugin for this scope. Keep this
            // object alive while the bridge's runtime processing is active.
            HapticDroneBridge bridge(argv[1]);
        }
        catch (const std::runtime_error& error) {
            // Report setup failures and return a nonzero process status to the caller.
            std::cerr << error.what() << std::endl;
            return 1;
        }

        return 0;
    }
};

int main(int argc, char* argv[])
{
    // Forward the process arguments to the class entry point.
    return HapticDroneBridge::main(argc, argv);
}

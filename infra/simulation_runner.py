#!/usr/bin/env python3
"""Infrastructure Simulation Runner - Launches and manages infrastructure simulations."""

import json
import argparse
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict


@dataclass
class SimulationConfig:
    """Configuration for a simulation."""
    simulation_id: str
    name: str
    sim_type: str  # highway_v2i, sensor_network, protocol_test, traffic_flow
    repository: str
    config: Dict = None
    status: str = "configured"  # configured, initializing, running, completed, failed
    created_at: str = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class SimulationRunner:
    """Executes infrastructure simulations."""

    SIMULATION_TYPES = {
        "highway_v2i": {
            "repository": "zayvora-highway-v2i",
            "description": "Highway V2I RSU simulation",
            "default_config": {
                "duration": 3600,
                "rsu_count": 5,
                "vehicle_count": 100,
                "simulation_speed": 1.0,
            },
        },
        "sensor_network": {
            "repository": "zayvora-sensor-net",
            "description": "Sensor network simulation",
            "default_config": {
                "num_sensors": 50,
                "coverage_area": 10000,
                "sampling_rate": 10,
                "network_topology": "mesh",
            },
        },
        "protocol_test": {
            "repository": "zayvora-protocol-lab",
            "description": "V2I protocol communication test",
            "default_config": {
                "test_duration": 600,
                "packet_size": 256,
                "transmission_rate": 100,
                "protocol_version": "v1",
            },
        },
        "traffic_flow": {
            "repository": "zayvora-sim-lab",
            "description": "Traffic flow simulation",
            "default_config": {
                "num_vehicles": 200,
                "road_length": 10000,
                "simulation_time": 3600,
                "traffic_model": "sumo",
            },
        },
    }

    def __init__(self, configs_dir: str = "simulation_configs"):
        self.configs_dir = Path(configs_dir)
        self.configs_dir.mkdir(exist_ok=True)
        self.simulations: Dict[str, SimulationConfig] = self._load_configs()

    def _load_configs(self) -> Dict[str, SimulationConfig]:
        """Load simulation configurations."""
        sims = {}
        for config_file in self.configs_dir.glob("*.json"):
            with open(config_file) as f:
                data = json.load(f)
                sim = SimulationConfig(**data)
                sims[sim.simulation_id] = sim
        return sims

    def _save_config(self, sim: SimulationConfig):
        """Save simulation configuration."""
        config_file = self.configs_dir / f"{sim.simulation_id}.json"
        with open(config_file, "w") as f:
            json.dump(asdict(sim), f, indent=2)

    def create_simulation(
        self,
        name: str,
        sim_type: str,
        custom_config: Optional[Dict] = None,
    ) -> SimulationConfig:
        """Create a new simulation configuration."""
        if sim_type not in self.SIMULATION_TYPES:
            raise ValueError(f"Unknown simulation type: {sim_type}")

        sim_info = self.SIMULATION_TYPES[sim_type]
        sim_id = f"sim_{int(datetime.now().timestamp())}"

        # Merge default config with custom config
        config = sim_info["default_config"].copy()
        if custom_config:
            config.update(custom_config)

        sim = SimulationConfig(
            simulation_id=sim_id,
            name=name,
            sim_type=sim_type,
            repository=sim_info["repository"],
            config=config,
            created_at=datetime.now().isoformat(),
        )

        self.simulations[sim_id] = sim
        self._save_config(sim)
        return sim

    def initialize_simulation(self, sim_id: str) -> SimulationConfig:
        """Initialize a simulation for running."""
        if sim_id not in self.simulations:
            raise ValueError(f"Simulation not found: {sim_id}")

        sim = self.simulations[sim_id]
        sim.status = "initializing"
        self._save_config(sim)
        return sim

    def start_simulation(self, sim_id: str) -> SimulationConfig:
        """Start running a simulation."""
        if sim_id not in self.simulations:
            raise ValueError(f"Simulation not found: {sim_id}")

        sim = self.simulations[sim_id]
        sim.status = "running"
        sim.started_at = datetime.now().isoformat()
        self._save_config(sim)
        return sim

    def complete_simulation(self, sim_id: str, results: Dict) -> SimulationConfig:
        """Mark simulation as complete."""
        if sim_id not in self.simulations:
            raise ValueError(f"Simulation not found: {sim_id}")

        sim = self.simulations[sim_id]
        sim.status = "completed"
        sim.completed_at = datetime.now().isoformat()
        sim.config["results"] = results
        self._save_config(sim)
        return sim

    def fail_simulation(self, sim_id: str, error: str) -> SimulationConfig:
        """Mark simulation as failed."""
        if sim_id not in self.simulations:
            raise ValueError(f"Simulation not found: {sim_id}")

        sim = self.simulations[sim_id]
        sim.status = "failed"
        sim.completed_at = datetime.now().isoformat()
        sim.config["error"] = error
        self._save_config(sim)
        return sim

    def list_simulations(
        self,
        sim_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[SimulationConfig]:
        """List simulations with optional filtering."""
        sims = self.simulations.values()
        if sim_type:
            sims = [s for s in sims if s.sim_type == sim_type]
        if status:
            sims = [s for s in sims if s.status == status]
        return sorted(sims, key=lambda x: x.created_at, reverse=True)

    def get_simulation(self, sim_id: str) -> SimulationConfig:
        """Get simulation configuration."""
        if sim_id not in self.simulations:
            raise ValueError(f"Simulation not found: {sim_id}")
        return self.simulations[sim_id]

    def list_available_simulations(self) -> Dict[str, Dict]:
        """List available simulation types."""
        return {
            sim_type: {
                "description": info["description"],
                "repository": info["repository"],
                "default_config": info["default_config"],
            }
            for sim_type, info in self.SIMULATION_TYPES.items()
        }

    def generate_simulation_command(self, sim_id: str) -> str:
        """Generate the command to run a simulation."""
        if sim_id not in self.simulations:
            raise ValueError(f"Simulation not found: {sim_id}")

        sim = self.simulations[sim_id]
        config_json = json.dumps(sim.config)
        return (
            f"python -m {sim.repository}.runner "
            f"--config '{config_json}' "
            f"--sim-id {sim_id}"
        )


def main():
    """CLI interface for simulation runner."""
    parser = argparse.ArgumentParser(description="Zayvora Infrastructure Simulation Runner")
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Create simulation
    create_parser = subparsers.add_parser("create", help="Create simulation")
    create_parser.add_argument("name", help="Simulation name")
    create_parser.add_argument("--type", required=True, help="Simulation type")
    create_parser.add_argument("--config", help="Custom config as JSON")

    # List available
    subparsers.add_parser("list-available", help="List available simulation types")

    # Initialize
    init_parser = subparsers.add_parser("init", help="Initialize simulation")
    init_parser.add_argument("sim_id", help="Simulation ID")

    # Start
    start_parser = subparsers.add_parser("start", help="Start simulation")
    start_parser.add_argument("sim_id", help="Simulation ID")

    # List
    list_parser = subparsers.add_parser("list", help="List simulations")
    list_parser.add_argument("--type", help="Filter by type")
    list_parser.add_argument("--status", help="Filter by status")

    # Get
    get_parser = subparsers.add_parser("get", help="Get simulation details")
    get_parser.add_argument("sim_id", help="Simulation ID")

    args = parser.parse_args()
    runner = SimulationRunner()

    try:
        if args.command == "create":
            custom_config = {}
            if args.config:
                custom_config = json.loads(args.config)

            sim = runner.create_simulation(
                name=args.name,
                sim_type=args.type,
                custom_config=custom_config,
            )
            print(f"✓ Simulation created: {sim.simulation_id}")
            print(f"  Name: {sim.name}")
            print(f"  Type: {sim.sim_type}")

        elif args.command == "list-available":
            sims = runner.list_available_simulations()
            print("\nAvailable Simulations:")
            for sim_type, info in sims.items():
                print(f"\n  {sim_type}")
                print(f"    {info['description']}")
                print(f"    Repository: {info['repository']}")

        elif args.command == "init":
            sim = runner.initialize_simulation(args.sim_id)
            print(f"✓ Simulation initialized: {sim.simulation_id}")

        elif args.command == "start":
            sim = runner.start_simulation(args.sim_id)
            print(f"✓ Simulation started: {sim.simulation_id}")

        elif args.command == "list":
            sims = runner.list_simulations(args.type, args.status)
            print(f"\n{len(sims)} simulation(s):")
            for sim in sims:
                print(f"  {sim.simulation_id} [{sim.status}] {sim.name}")

        elif args.command == "get":
            sim = runner.get_simulation(args.sim_id)
            print(f"\nSimulation: {sim.simulation_id}")
            print(f"  Name: {sim.name}")
            print(f"  Type: {sim.sim_type}")
            print(f"  Status: {sim.status}")
            print(f"  Repository: {sim.repository}")

        else:
            parser.print_help()

    except Exception as e:
        print(f"✗ Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())

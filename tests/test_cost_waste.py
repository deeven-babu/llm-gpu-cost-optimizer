"""
Tests for Cost Waste Detector (Phase 12)

Tests the new cost waste analysis functionality without modifying
existing tests or weakening existing behavior.
"""

import pytest
import utils.cost_waste as cost_waste
from utils.models import get_all_models
from utils.router import select_model


class TestCostWasteAnalyzer:
    """Tests for the analyze_cost_waste function."""

    def test_cache_hit_is_cache_optimized(self):
        """Cache-hit requests should be marked as Cache Optimized, not waste."""
        request = {
            "cache_hit": True,
            "required_capability": 31,
            "selected_model": "large",
            "selected_tier": "EXPENSIVE",
        }
        result = cost_waste.analyze_cost_waste(request)
        assert result["optimization_status"] == cost_waste.STATUS_CACHE_OPTIMIZED

    def test_right_sized_request(self):
        """Request already using cheapest capable model should be Right-Sized."""
        # Small model has capability 40, so a request requiring 30 should use small
        request = {
            "cache_hit": False,
            "required_capability": 30,
            "selected_model": "small",
            "selected_tier": "CHEAP",
            "model_capability": 40,
            "input_tokens": 100,
            "output_tokens": 100,
        }
        result = cost_waste.analyze_cost_waste(request)
        assert result["optimization_status"] == cost_waste.STATUS_RIGHT_SIZED
        assert result["potential_saving_percent"] == 0.0

    def test_potential_over_provisioning(self):
        """Request using expensive model when cheaper capable model exists."""
        # Required capability 31, selected large (capability 95)
        # Cheapest capable model is small (capability 40)
        request = {
            "cache_hit": False,
            "required_capability": 31,
            "selected_model": "large",
            "selected_tier": "EXPENSIVE",
            "model_capability": 95,
            "input_tokens": 100,
            "output_tokens": 100,
        }
        result = cost_waste.analyze_cost_waste(request)
        assert result["optimization_status"] == cost_waste.STATUS_POTENTIAL_WASTE
        assert result["recommended_model"] == "small"
        assert result["potential_saving_percent"] > 0

    def test_missing_required_capability(self):
        """Request with missing required capability should return unknown."""
        request = {
            "cache_hit": False,
            "selected_model": "large",
        }
        result = cost_waste.analyze_cost_waste(request)
        assert result["optimization_status"] == cost_waste.STATUS_UNKNOWN

    def test_missing_model_info(self):
        """Request with missing model info should not crash."""
        request = {
            "cache_hit": False,
            "required_capability": 50,
        }
        result = cost_waste.analyze_cost_waste(request)
        assert "optimization_status" in result

    def test_empty_request(self):
        """Empty request should return unknown status."""
        result = cost_waste.analyze_cost_waste(None)
        assert result["optimization_status"] == cost_waste.STATUS_UNKNOWN
        result = cost_waste.analyze_cost_waste({})
        assert result["optimization_status"] == cost_waste.STATUS_UNKNOWN

    def test_routing_inconsistency(self):
        """Test routing inconsistency detection.
        
        When required capability is 70 and selected model is SMALL (capability 40),
        this is a routing inconsistency because the selected model cannot handle the requirement.
        """
        request = {
            "cache_hit": False,
            "required_capability": 70,
            "selected_model": "small",
            "selected_tier": "CHEAP",
            "input_tokens": 100,
            "output_tokens": 100,
        }
        result = cost_waste.analyze_cost_waste(request)
        assert result["optimization_status"] == cost_waste.STATUS_ROUTING_INCONSISTENCY

    def test_right_sized_with_required_quality(self):
        """Test right-sized detection using required_quality field (DB format)."""
        # complexity=30, quality=60, task_type=simple
        # required_capability = 30*0.5 + 60*0.35 + 0*0.15 = 15 + 21 + 0 = 36
        # Small model (capability 40) is the cheapest capable model
        request = {
            "cache_hit": False,
            "complexity": 30,
            "required_quality": 60,
            "task_type": "simple",
            "selected_model": "small",
            "selected_tier": "CHEAP",
            "input_tokens": 100,
            "output_tokens": 100,
        }
        result = cost_waste.analyze_cost_waste(request)
        assert result["optimization_status"] == cost_waste.STATUS_RIGHT_SIZED

    def test_potential_waste_with_required_quality(self):
        """Test potential waste detection using required_quality field (DB format)."""
        # complexity=50, quality=80, task_type=summarization
        # required_capability = 50*0.5 + 80*0.35 + 5*0.15 = 25 + 28 + 0.75 = 53.75
        # Cheapest capable model is medium (capability 70)
        # If large is selected, it's potential waste
        request = {
            "cache_hit": False,
            "complexity": 50,
            "required_quality": 80,
            "task_type": "summarization",
            "selected_model": "large",
            "selected_tier": "EXPENSIVE",
            "input_tokens": 100,
            "output_tokens": 100,
        }
        result = cost_waste.analyze_cost_waste(request)
        assert result["optimization_status"] == cost_waste.STATUS_POTENTIAL_WASTE
        assert result["recommended_model"] == "medium"


class TestCostWasteStatistics:
    """Tests for the get_cost_waste_statistics function."""

    def test_empty_history(self):
        """Empty history should return zero statistics."""
        result = cost_waste.get_cost_waste_statistics([])
        assert result["potential_waste_requests"] == 0
        assert result["estimated_avoidable_cost"] == 0.0
        assert result["biggest_waste_pattern"] is None

    def test_all_right_sized(self):
        """All right-sized requests should show zero waste."""
        requests = [
            {
                "cache_hit": False,
                "required_capability": 30,
                "selected_model": "small",
                "selected_tier": "CHEAP",
                "model_capability": 40,
                "input_tokens": 100,
                "output_tokens": 100,
                "task_type": "simple",
            },
        ]
        result = cost_waste.get_cost_waste_statistics(requests)
        assert result["potential_waste_requests"] == 0
        assert result["right_sized_count"] == 1

    def test_potential_waste_request(self):
        """Test detection of potential waste."""
        requests = [
            {
                "cache_hit": False,
                "required_capability": 31,
                "selected_model": "large",
                "selected_tier": "EXPENSIVE",
                "model_capability": 95,
                "input_tokens": 100,
                "output_tokens": 100,
                "task_type": "summarization",
            },
        ]
        result = cost_waste.get_cost_waste_statistics(requests)
        assert result["potential_waste_requests"] == 1
        assert result["estimated_avoidable_cost"] > 0

    def test_cache_optimized_count(self):
        """Cache hits should be counted as cache optimized."""
        requests = [
            {
                "cache_hit": True,
                "required_capability": 30,
                "selected_model": "small",
                "selected_tier": "CHEAP",
            },
        ]
        result = cost_waste.get_cost_waste_statistics(requests)
        assert result["cache_optimized_count"] == 1
        assert result["potential_waste_requests"] == 0


class TestExistingBehaviorPreserved:
    """Tests to verify existing behavior is not broken."""

    def test_existing_model_capabilities_unchanged(self):
        """Verify model capabilities haven't changed."""
        models = get_all_models()
        assert models["small"]["capability"] == 40
        assert models["medium"]["capability"] == 70
        assert models["large"]["capability"] == 95

    def test_existing_router_logic_unchanged(self):
        """Verify router still selects cheapest capable model."""
        result = select_model(30)
        assert result["selected_model"] == "small"
        result = select_model(50)
        assert result["selected_model"] == "medium"
        result = select_model(80)
        assert result["selected_model"] == "large"
        result = cost_waste.analyze_cost_waste(None)
        assert result["optimization_status"] == cost_waste.STATUS_UNKNOWN
        result = cost_waste.analyze_cost_waste({})
        assert result["optimization_status"] == cost_waste.STATUS_UNKNOWN
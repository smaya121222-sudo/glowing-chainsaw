"""RSA + Asset generation endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from typing import Optional

from backend.config import get_settings
from backend.services.rsa_generator import RSAGenerator, SERVICE_HEADLINES
from backend.services.asset_generator import AssetGenerator

router = APIRouter(prefix="/generate", tags=["generate"])


@router.get("/rsas")
def generate_rsas(
    service: str | None = Query(default=None, description="Service key, e.g. 'diagnostics'"),
    final_url: str = Query(default=""),
    settings=Depends(get_settings),
):
    """Generate RSA ad copy for one or all service categories."""
    gen = RSAGenerator(settings=settings)
    if service:
        if service not in SERVICE_HEADLINES:
            return {
                "error": f"Unknown service '{service}'.",
                "available_services": list(SERVICE_HEADLINES.keys()),
            }
        rsa = gen.generate_for_service(service, final_url=final_url)
        return {"service": service, "rsa": rsa.to_dict()}
    else:
        rsas = gen.generate_all_services(final_url=final_url)
        return {
            "services": list(rsas.keys()),
            "rsas": {k: v.to_dict() for k, v in rsas.items()},
        }


@router.get("/assets")
def generate_assets(
    base_url: str = Query(default=""),
    settings=Depends(get_settings),
):
    """Generate all assets: call, callouts, sitelinks, snippets."""
    gen = AssetGenerator(settings=settings)
    return gen.generate_all(base_url=base_url)


@router.get("/services")
def list_services():
    """List all available service category keys."""
    return {"services": list(SERVICE_HEADLINES.keys())}

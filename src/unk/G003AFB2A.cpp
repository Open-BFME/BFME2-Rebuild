// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003AFB2A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x003AFB2A size=151 name=?rva003AFB2A@Rva003AFB2A@@QAEXPAVCoord3D@@MMII@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003AFBC1 size=170 name=?Rva003AFBC1Write@@YAXPBDPAVFile@@PAI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003AFC6B size=159 name=?Rva003AFC6BWrite@@YAXPAVFile@@PAI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
namespace FXParticleSystem {

enum ModuleCategory {
	MODULE_COLOR,
	MODULE_ALPHA,
	MODULE_UPDATE,
	MODULE_PHYSICS,
	MODULE_EMISSION_VELOCITY,
	MODULE_EMISSION_VOLUME,
	MODULE_DRAW,
	MODULE_WIND,
	MODULE_EVENT
};

static const char *const s_moduleCategoryNames[][2] = {
	{ "Color", "Color" },
	{ "Alpha", "Alpha" },
	{ "Update", "Update" },
	{ "Physics", "Physics" },
	{ "Emission Velocity", "EmissionVelocity" },
	{ "Emission Volume", "EmissionVolume" },
	{ "Draw", "Draw" },
	{ "Wind", "Wind" },
	{ "Event", "Event" }
};

// FUNCTION: BFME2 0x003AFD0A size=12 name=?GetName@FXParticleSystem@@YAPBDW4ModuleCategory@1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
const char *GetName(ModuleCategory category)
{
	return s_moduleCategoryNames[category][0];
}

// FUNCTION: BFME2 0x003AFD16 size=12 name=?GetKey@FXParticleSystem@@YAPBDW4ModuleCategory@1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
const char *GetKey(ModuleCategory category)
{
	return s_moduleCategoryNames[category][1];
}

} // namespace FXParticleSystem

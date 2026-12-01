// FXParticleSystem/ButterflyDrawModuleTemplate.h: FXParticleSystem::ButterflyDrawModuleTemplate,
// the parsed INI description of the butterfly draw module of a particle system.
//
// Retail facts (game.dat 1.06):
// - parse(INI *) is a non-virtual thiscall that hands this object and an empty
//   FieldParse table to INI::initFromINI.
// - Layout and bases are not yet established; only the proven members are declared.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_BUTTERFLYDRAWMODULETEMPLATE_H
#define BFME2_FXPARTICLESYSTEM_BUTTERFLYDRAWMODULETEMPLATE_H

class INI;

namespace FXParticleSystem {

class ButterflyDrawModuleTemplate {
public:
	void parse(INI *ini);
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_BUTTERFLYDRAWMODULETEMPLATE_H

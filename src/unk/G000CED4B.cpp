// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000CED4B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/AssetList.h"
#include "Common/ThingFactory.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/FXList.h"
#include "GameLogic/Module/W3DTreeDrawModuleData.h"

// FUNCTION: BFME2 0x000CED4B size=150 name=?Rva000CED4BUpdate@@YAXPAXPAVAssetList@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// The tree's model, texture, topple/bounce FX, stump and morph tree are the assets it needs.
void getTreeDrawAssetList(const W3DTreeDrawModuleData *data, AssetList &assets, Int context)
{
	assets << data->m_modelName;
	assets << data->m_textureName;
	if (data->m_toppleFX != NULL)
		data->m_toppleFX->rva001E11F8(assets, context);
	if (data->m_bounceFX != NULL)
		data->m_bounceFX->rva001E11F8(assets, context);
	if (!data->m_stumpName.isEmpty())
		assets << data->m_stumpName;
	if (!data->m_morphTree.isEmpty())
	{
		const ThingTemplate *tmpl = TheThingFactory->findTemplate(data->m_morphTree);
		if (tmpl != NULL)
			const_cast<ThingTemplate *>(tmpl)->GetAssetList((Int)&assets, context);
	}
	if (data->m_morphFX != NULL)
		data->m_morphFX->rva001E11F8(assets, context);
}

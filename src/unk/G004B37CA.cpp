// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004B37CA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/BaseUpgrade.h"
#include "GameLogic/Module/BaseUpgradeModuleData.h"
#include "Common/CreateMask.h"
#include "Common/Coord3D.h"
#include "Common/Player.h"
#include "Common/ThingFactory.h"
#include "GameLogic/Object.h"
#include "GameLogic/AI.h"
#include "GameLogic/AIPathfind.h"
#include "GameClient/Drawable.h"
#include "WWMath/Matrix3D.h"
#include <string.h>
// FUNCTION: BFME2 0x004B37CA size=555 name=?upgradeImplementation@BaseUpgrade@@MAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Builds the module's building at the owner's placement bone (or at the owner itself when the
// bone index is out of range) and hands it to the controlling player as a new structure.
void BaseUpgrade::upgradeImplementation()
{
	Object *obj = getObject();
	const BaseUpgradeModuleData *data = static_cast<const BaseUpgradeModuleData *>(m_moduleData);
	if (obj == NULL)
		return;
	Player *player = obj->getControllingPlayer();
	if (player == NULL)
		return;
	Drawable *draw = obj->getDrawable();
	if (draw == NULL)
		return;
	const ThingTemplate *tmpl = TheThingFactory->findTemplate(data->m_buildingTemplateName);
	if (tmpl == NULL)
		return;

	Coord3D positions[32];
	Matrix3D transforms[32];
	Int index = data->m_placementIndex;
	Int count = draw->getPristineBonePositions(data->m_placementPrefix.str(), 1, positions, transforms, 32, 0);

	Coord3D pos;
	Real angle;
	if (index > 0 && index < count)
	{
		Matrix3D world(true);
		obj->convertBonePosToWorldPos(NULL, &transforms[index], NULL, &world);
		pos.x = world.Get_X_Translation();
		pos.y = world.Get_Y_Translation();
		pos.z = world.Get_Z_Translation();
		angle = world.Get_Z_Rotation();
	}
	else
	{
		const Coord3D *objPos = obj->getPosition();
		pos.set(objPos->x, objPos->y, objPos->z);
		angle = obj->getTransformMatrix()->Get_Z_Rotation();
	}

	CreateMask mask;
	memset(&mask, 0, sizeof(mask));
	Object *building = TheThingFactory->newObject(tmpl, player->getDefaultTeam(), &mask, INVALID_ID);
	building->setProducer(obj);
	building->setBuilder(obj);
	building->setPosition(&pos);
	building->setOrientation(angle);
	TheAI->pathfinder()->AddObjectToPathfindMap(building);
	player->onStructureCreated(obj, building);
}

// FUNCTION: BFME2 0x004B39F5 size=7 name=?get@Rva004B39F5LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
